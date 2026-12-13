"""PDF Engine 8.0: conservative, private, image-based evidence collection."""
import os, re, hashlib, json, unicodedata, importlib, tempfile, sys
from pathlib import Path
from difflib import get_close_matches
from functools import lru_cache
import numpy as np
from PIL import Image, ImageOps, ImageFilter
from quality import ANS, SOL, OPT, INVALID, EXAM, YEAR, NUM, BONUS
from batch6 import BOOKS, MODEL, groups, parse_batch
from vision6 import visual_text, angle, read_page
from full6 import valid

LEGAL = """değildir olamaz yapılamaz uygulanmaz hariç ancak yalnızca istisna
kanun madde süre gün hafta ay yıl lira yüzde yaş iptal idare mahkeme
mahkemesi milletvekili meclisi tebligat zamanaşımı icra yetkili yetkisiz
kesinleşme haciz mahkûmiyet taraflar davacı sanık Cumhurbaşkanı""".lower().split()
CRITICAL = re.compile(r"\d+(?:[./,]\d+)*|[^\w\s]|\b(?:en\s+(?:az|çok|geç|fazla)|I{1,3}|IV|VI{0,3}|IX|X|"
    + "|".join(LEGAL) + r"|\w*(?:maz|mez|mayan|meyen|memiş|mamış|mamalı|memeli|sız|siz|suz|süz))\b",re.I)
FIELDS = ('stem','choices','exam_name','exam_year','correct','number','source_page')

def norm(v):
    if isinstance(v,list):
        return tuple(map(norm,v))
    if isinstance(v,str):
        return ' '.join(unicodedata.normalize('NFC',v).split())
    return v

def compare(a,b):
    flags=[k for k in FIELDS if norm(a.get(k))!=norm(b.get(k))]
    for i,(x,y) in enumerate(zip([a['stem']]+a['choices'],[b['stem']]+b['choices'])):
        if CRITICAL.findall(norm(x))!=CRITICAL.findall(norm(y)):
            flags.append('critical_'+str(i))
        if re.findall(r'\b[IVX]+[.)-]',x)!=re.findall(r'\b[IVX]+[.)-]',y):
            flags.append('premise_'+str(i))
    return flags

@lru_cache(8192)
def suspect(word):
    word=word.lower()
    return len(word)>=5 and word not in LEGAL and bool(get_close_matches(word,LEGAL,1,.84))

def enhance(im):
    # Continuous background correction, no binary threshold or erosion.
    bg=im.resize((max(1,im.width//24),max(1,im.height//24))).filter(ImageFilter.MaxFilter(5)).resize(im.size)
    arr=np.asarray(im,dtype=np.float32)*255/np.maximum(120,np.asarray(bg))
    return ImageOps.autocontrast(Image.fromarray(np.clip(arr,0,255).astype('uint8')),cutoff=0)

def page_image(doc,p):
    page=doc[p-1]
    try:
        im=page.render(scale=3100/page.get_height(),grayscale=True).to_pil().copy()
    finally:
        page.close()
    return im.rotate(angle(im),resample=Image.Resampling.BILINEAR,fillcolor=255)

def parse(texts,ref,book,cat,topic):
    text='\n'.join(texts.values())
    if INVALID.search(text):return None,'invalid'
    if BONUS.search(text):return None,'unsafe'
    keys=list(ANS.finditer(text))
    if len(keys)!=1:return None,'no_key'
    if len(list(OPT.finditer(text[:keys[0].start()])))<5:return None,'no_options'
    rows,rev=parse_batch(texts,cat,topic)
    if len(rows)>1:return None,'duplicate'
    if len(rows)!=1 or rev:return None,'unparsed'
    q=rows[0]
    q['book']=book
    if not valid(q,ref,book) or q['correct']!=ord(keys[0][1].upper())-65:return None,'unsafe'
    return q,'candidate'

def detail(api,im,tsv):
    # Store geometry and alternate readings only. Never substitute dictionary words.
    from region73 import tess_image
    boxes=[]
    for line in tsv.splitlines():
        t=line.split('\t',11)
        if len(t)!=12 or t[0]!='5' or not t[-1].strip():continue
        x,y,w,h=map(int,t[6:10])
        token=t[-1].strip(".,;:?")
        if re.fullmatch(r'[A-E]\)|[IVX]+[.)-]?|Cevap',token,re.I):
            boxes.append(('key' if token.lower()=='cevap' else 'marker',x,y,w,h))
        elif float(t[10])<60 or suspect(token):
            boxes.append(('word',x,y,w,h))
    out=[]
    for kind,x,y,w,h in sorted(boxes)[:16]:
        if w<1 or h<1:continue
        right=min(im.width,x+(w*3 if kind=='key' else w)+4)
        if kind=='marker':
            right=min([u-2 for k,u,v,_,_ in boxes if k=='marker' and u>x+w and abs(v-y)<h*.55]+[im.width])
        box=(max(x-4,0),max(y-5,0),right,min(im.height,y+h+6))
        crop=im.crop(box)
        big=crop.resize((crop.width*2,crop.height*2),Image.Resampling.LANCZOS)
        alt=tess_image(api,ImageOps.expand(big,18,255),7)[0].strip()
        out.append([kind,box,alt[:240]])
    return out

def process(r,book,get_page,api,paddle):
    from region73 import tess_image,paddle_image,tsv_lines,anchors
    ref=r['reference']
    p=ref['source_page']
    data=dict(id=r['id'],readings={},flags=[],reason='no_chapter',boxes=[],details=[])
    group=next(groups(BOOKS[book],{p,p+1}),None)
    if not group or group[0][0]!=p:return data
    pages,cat,topic=group
    im,starts=get_page(p)
    hits=[i for i,a in enumerate(starts) if a[2]==ref['number']]
    if len(hits)!=1:
        data['reason']='duplicate' if hits else 'no_anchor'
        return data
    i=hits[0]
    last=i+1==len(starts)
    top=max(0,starts[i][0]-10)
    end=im.height if last else starts[i+1][0]-4
    if end-top<80:
        data['reason']='unsafe'
        return data
    images={p:im.crop((0,top,im.width,end))}
    data['boxes'].append([p,0,top,im.width,end])
    for mode in ('visual','enhanced','paddle'):
        if mode=='paddle' and (r.get('regions') or {}).get('paddle'):continue
        if mode=='enhanced' and 'visual' in data['readings'] and not compare(data['readings']['visual'],ref):continue
        texts={}
        for page in pages:
            if page!=p:
                if not last or ANS.search(texts[p]):break
                im2,a2=get_page(page)
                if not a2:break
                until=a2[0][0]-5
                if until<100:break
                if page not in images:
                    images[page]=im2.crop((0,0,im2.width,until))
                    data['boxes'].append([page,0,0,im2.width,until])
            img=ImageOps.expand(images[page],24,255)
            if mode=='paddle':
                texts[page]=paddle_image(paddle,enhance(img))
            else:
                if mode=='enhanced':
                    img=enhance(img).resize((int(img.width*1.2),int(img.height*1.2)),Image.Resampling.LANCZOS)
                raw,tsv=tess_image(api,img,6)
                texts[page]=visual_text(img,tsv,api) if mode=='visual' else raw
                if mode=='visual':data['details'].append([page,detail(api,img,tsv)])
        q,reason=parse(texts,ref,book,cat,topic)
        data[mode]=reason
        if reason=='invalid':
            data['reason']='invalid'
            return data
        if q:data['readings'][mode]=q
        elif not data['readings']:data['reason']=reason
    if not data['readings'] and any(data.get(k)=='unsafe' for k in ('visual','enhanced','paddle')):
        data['reason']='unsafe'
    found=list(data['readings'].values())
    if found:
        data['reason']='candidate'
        data['flags']=compare(found[0],ref)
        if data['flags']:data['reason']='conflict'
        others=found[1:]+[r.get('candidate')]+list((r.get('regions') or {}).values())+list((r.get('native_data') or {}).values())
        if any(isinstance(q,dict) and 'choices' in q and compare(found[0],q) for q in others):
            data['reason']='conflict'
    return data

def fallback(data,r,book,read):
    # A full-page pass can recover a damaged anchor. It cannot override a
    # competing reading or an answer rejected as ambiguous in a measured crop.
    if data['reason'] not in ('no_anchor','no_header','no_text','unparsed','no_options'):
        return data
    ref=r['reference']
    p=ref['source_page']
    for block,cat,topic in groups(BOOKS[book],{p,p+1}):
        if block[0]!=p:continue
        texts={j:read(j) for j in block}
        if any(INVALID.search(t) or BONUS.search(t) for t in texts.values()):return data
        good,bad=parse_batch(texts,cat,topic)
        if any(x['page']==p and x['number']==ref['number'] for x in bad):return data
        hits=[dict(x,book=book) for x in good if x['source_page']==p and x['number']==ref['number']]
        if len(hits)!=1 or not valid(hits[0],ref,book):return data
        c=hits[0]
        data['fallback_from']=data['reason']
        data['method']='pdfium-2850-full'
        data['readings']['visual']=c
        data['flags']=compare(c,ref)
        others=[r.get('candidate')]+list((r.get('regions') or {}).values())+list((r.get('native_data') or {}).values())
        data['reason']='conflict' if data['flags'] or any(isinstance(q,dict) and 'choices' in q and compare(c,q) for q in others) else 'candidate'
    return data

def run():
    from region73 import tess_image,tsv_lines,anchors,PaddleOCR
    from pypdfium2 import PdfDocument
    import tesserocr
    book=os.environ['BOOK']
    api=importlib.import_module('import').API()
    def pending():
        v=api.rpc('v8_get',dict(book=book))
        if v['sha']!=BOOKS[book]['sha']:raise ValueError()
        return v['rows']
    rows=pending()
    if not rows:return
    path=Path(os.environ['OCR6_MODEL_DIR'])
    if hashlib.sha256((path/'tur.traineddata').read_bytes()).hexdigest()!=MODEL:raise ValueError()
    paddle=PaddleOCR(device='cpu',lang='tr',ocr_version='PP-OCRv5',
        text_detection_model_name='PP-OCRv5_mobile_det',text_recognition_model_name='latin_PP-OCRv5_mobile_rec',
        use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False,
        enable_mkldnn=False,text_det_limit_side_len=3100,text_det_limit_type='max',text_rec_score_thresh=0.0,cpu_threads=2)
    pdf=api.pdf(book)
    sha=hashlib.sha256(pdf).hexdigest()
    if sha!=BOOKS[book]['sha']:raise ValueError()
    doc=PdfDocument(pdf)
    if len(doc)!=BOOKS[book]['pages']:raise ValueError()
    with tesserocr.PyTessBaseAPI(path=str(path.resolve()),lang='tur',psm=6,oem=1) as tess:
        @lru_cache(4)
        def get_page(p):
            im=page_image(doc,p)
            lines=tsv_lines(tess_image(tess,im,6)[1])
            a=anchors(lines)
            if not a:
                a=anchors(tsv_lines(tess_image(tess,enhance(im),3)[1]))
            return im,a
        @lru_cache(4)
        def full_page(p):
            tess.SetPageSegMode(6)
            tess.ClearAdaptiveClassifier()
            return read_page(doc,p,tess,force=True)[0]
        count=0
        while rows:
            batch=[]
            for r in rows:
                batch.append(fallback(process(r,book,get_page,tess,paddle),r,book,full_page))
                if len(batch)==2 or r is rows[-1]:
                    api.rpc('v8_save',dict(book=book,sha=sha,rows=batch))
                    count+=len(batch)
                    print('Saved private attempts',count,flush=True)
                    batch=[]
            if os.environ.get('PILOT')=='1':break
            more=pending()
            if more and more[0]['id']<=rows[-1]['id']:raise ValueError()
            rows=more
    doc.close()

if __name__=='__main__':
    try:run()
    except Exception:
        print('PDF8 interrupted, private checkpoints retained.',file=sys.stderr)
        sys.exit(1)

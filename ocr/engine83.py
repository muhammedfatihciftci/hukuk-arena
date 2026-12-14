"""8.3 Targeted PDF replay. No question-bank writes, no baseline text input."""
import hashlib, importlib, os, re, sys
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageOps
import tesserocr
from pypdfium2 import PdfDocument
from batch6 import BOOKS,MODEL,groups,parse_batch
from engine8 import enhance,compare
from quality import YEAR,NUM,EXAM,SOL,ANS,INVALID,BONUS
from vision6 import angle,visual_text
from full6 import valid

def segment(text,number):
    lines=text.splitlines()
    headers=[]
    for i,line in enumerate(lines):
        if not YEAR.match(line): continue
        for j in range(i+1,min(i+6,len(lines))):
            if YEAR.match(lines[j]) or SOL.search(lines[j]) or ANS.search(lines[j]):break
            n=NUM.match(lines[j])
            if n:
                if EXAM.search(' '.join(lines[i:j])):headers.append((i,int(n[1])))
                break
    hits=[i for i,(_,n) in enumerate(headers) if n==number]
    if number is None:return '\n'.join(lines[:headers[0][0]]) if headers else ''
    if len(hits)!=1:return None,len(hits)>1,False
    i=hits[0]
    last=i==len(headers)-1
    return '\n'.join(lines[headers[i][0]:len(lines) if last else headers[i+1][0]]),False,last

def assess(loc,read):
    book=loc['book']
    p,n=loc['page'],loc['number']
    result={'location':loc,'status':'unreadable','passes':[]}
    group=next(groups(BOOKS[book],{p,p+1}),None)
    if not group or group[0][0]!=p or group[1]=='Milletlerarası Kamu Hukuku':
        result['status']='no_chapter'
        return result
    pages,cat,topic=group
    ref=dict(source_page=p,number=n)
    hits=[]
    for mode in (3,6):
        body,duplicate,last=segment(read(p,mode),n)
        info={'mode':mode,'page':p}
        result['passes'].append(info)
        if duplicate:
            result['status']='ambiguous'
            return result
        if not body:
            info['reason']='header'
            continue
        texts={p:body}
        if not ANS.search(body) and last and p+1 in pages:
            extra=segment(read(p+1,mode),None)
            if extra:
                texts[p+1]=extra
                info['continuation']=p+1
        alltext='\n'.join(texts.values())
        if INVALID.search(alltext):
            result['status']='invalid'
            return result
        keys=list(ANS.finditer(alltext))
        if BONUS.search(alltext) or len(keys)>1:
            result['status']='unsafe'
            return result
        if not keys:
            info['reason']='key'
            continue
        info['key']=ord(keys[0][1].upper())-65
        rows,reviews=parse_batch(texts,cat,topic)
        if len(rows)!=1 or reviews:
            info['reason']=reviews[0]['reason'] if reviews else 'layout'
            continue
        q=dict(rows[0],book=book)
        if not valid(q,ref,book) or info['key']!=q['correct']:
            result['status']='unsafe'
            return result
        q.pop('explanation',None)
        hits.append(q)
    if len({a['key'] for a in result['passes'] if 'key' in a})>1:
        result['status']='unsafe'
    elif len(hits)==2 and compare(*hits):
        result.update(status='ambiguous',differences=compare(*hits),alternatives=hits)
    elif hits:
        result.update(status='candidate',candidate=hits[0],matching_passes=len(hits))
    return result

def reader(doc,api):
    @lru_cache(4)
    def raster(p):
        pg=doc[p-1]
        try: im=pg.render(scale=3650/pg.get_height(),grayscale=True).to_pil().copy()
        finally:pg.close()
        im=im.rotate(angle(im),resample=Image.Resampling.BILINEAR,fillcolor=255)
        w,h=im.size
        return im.crop((int(w*.025),int(h*.045),int(w*.975),int(h*.99)))
    @lru_cache(12)
    def read(p,mode):
        im=raster(p)
        if mode==6:
            im=enhance(im.resize((round(im.width*.89),round(im.height*.89)),Image.Resampling.LANCZOS))
        im=ImageOps.expand(im,30,255)
        api.ClearAdaptiveClassifier()
        api.SetPageSegMode(mode)
        api.SetImage(im)
        api.SetSourceResolution(300)
        api.Recognize()
        text=api.GetUTF8Text() if mode==3 else visual_text(im,api.GetTSVText(0),api)
        return re.sub(r'\n[ \t]*\n+', '\n',text)
    return read

def allowed_request(event,args):
    if event=='urllib.Request':
        url=args[0]
        if not (url=='https://hukukarena.fun/config.json' or url.startswith('https://labzhqsgyothwwxjlapu.supabase.co/')):
            raise PermissionError('Outside project')
def run():
    sys.addaudithook(allowed_request)
    book=os.environ['BOOK']
    spec=BOOKS[book]
    client=importlib.import_module('import').API()
    def pending():
        data=client.rpc('v83_get',dict(book=book))
        if data['sha']!=spec['sha']:raise ValueError()
        return data['rows']
    rows=pending()
    if not rows:return
    model=Path(os.environ['OCR6_MODEL_DIR'])
    if hashlib.sha256((model/'tur.traineddata').read_bytes()).hexdigest()!=MODEL:raise ValueError()
    pdf=client.pdf(book)
    if hashlib.sha256(pdf).hexdigest()!=spec['sha']:raise ValueError()
    doc=PdfDocument(pdf)
    try:
        if len(doc)!=spec['pages']:raise ValueError()
        with tesserocr.PyTessBaseAPI(path=str(model.resolve()),lang='tur',psm=3,oem=1) as api:
            read=reader(doc,api)
            while rows:
                for row in rows:
                    results=[]
                    for loc in row['locations']:
                        if loc['hash']!=spec['sha'] or loc['book']!=book or not 1<=loc['page']<=len(doc):raise ValueError()
                        results.append(assess(loc,read))
                    item={'id':row['id'],'results':results}
                    client.rpc('v83_save',dict(book=book,sha=spec['sha'],item=item))
                more=pending()
                if more and more[0]['id']<=rows[-1]['id']:raise ValueError()
                rows=more
    finally:doc.close()

if __name__=='__main__':
    try:run()
    except Exception:
        print('Private replay interrupted. Checkpoints preserved.',file=sys.stderr)
        sys.exit(1)

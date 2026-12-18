"""Offline BelgeX/Tesseract adapter. Never writes to a database."""
import argparse, hashlib, json, math, os, re
from pathlib import Path
from collections import Counter
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps
from quality import YEAR, NUM, SOL, ANS, EXAM, INVALID, BONUS, clean
from vision6 import angle

def layout(im):
    gray=im.convert('L')
    gray.thumbnail((620,880))
    m=np.array(gray)<170
    h,w=m.shape
    a=m[int(.11*h):int(.92*h),:]
    # A gutter must persist across the body, with substantial ink on both sides.
    blank=a.mean(0)<.009
    cuts=[]
    for x,y in np.flatnonzero(np.diff(np.r_[False,blank,False])).reshape(-1,2):
        if y-x<w*.026 or not .23<(x+y)/2/w<.77: continue
        if min(a[:,int(.05*w):x].sum(),a[:,y:int(.95*w)].sum())<a.sum()*.16:continue
        if ((a[:,:x].sum(1)>4)&(a[:,y:].sum(1)>4)).mean()>.08:
            cuts.append((x+y)/2/w)
    # Distinguish continuous vertical rules from letters aligned down the page.
    ruled=False
    for x in np.flatnonzero(a.mean(0)>.10):
        if not .06*w<x<.94*w:continue
        col=a[:,x-1:x+2].any(1).astype(int)
        if np.convolve(col,np.ones(62),'valid').max(initial=0)>=60:
            ruled=True;break
    return cuts,bool(ruled),float(m.mean())

def raster(page,dpi):
    w,h=page.get_size()
    scale=min(dpi/72,math.sqrt(24000000/max(1,w*h)))
    b=page.render(scale=scale,grayscale=True)
    try:return b.to_pil().copy(),round(scale*72)
    finally:b.close()

def read(page,model,force=False):
    preview,_=raster(page,84)
    cuts,ruled,ink=layout(preview)
    meta=dict(cuts=cuts,grid=ruled,confidence=None,method='text',flags=[])
    if len(cuts)>2:meta['flags'].append('complex_layout')
    bounds=[0,*cuts,1]
    layer=page.get_textpage()
    try:
        w,h=page.get_size()
        text='\n'.join(layer.get_text_bounded(l*w,0,r*w,h) for l,r in zip(bounds,bounds[1:]))
    finally:layer.close()
    text=text.replace('\r','').replace('\x02','').replace('\xad','')
    if not force and sum(x.isalpha() for x in text)>=25 and text.count('\ufffd')<max(1,len(text)*.005):
        return text,meta
    if ink<.00045 and not text.strip():
        meta['method']='blank'
        return '',meta
    import tesserocr
    im,dpi=raster(page,360 if ink<.065 or preview.getextrema()[0]>60 else 300)
    contrast=np.percentile(np.asarray(preview),98)-np.percentile(np.asarray(preview),2)
    if contrast<185: im=ImageOps.autocontrast(im,cutoff=(.3,.3))
    a=angle(im)
    if abs(a)>.09:im=im.rotate(a,resample=Image.Resampling.BILINEAR,fillcolor=255,expand=True)
    scores=[]; parts=[]
    meta.update(image_size=list(im.size),word_boxes=[])
    with tesserocr.PyTessBaseAPI(path=str(model),lang='tur',oem=1,psm=6 if cuts else 3) as api:
        for l,r in zip(bounds,bounds[1:]):
            api.SetImage(im.crop((round(l*im.width),0,round(r*im.width),im.height)))
            api.SetSourceResolution(dpi)
            parts.append(api.GetUTF8Text())
            scores.extend(api.AllWordConfidences())
            for line in api.GetTSVText(0).splitlines():
                fields=line.split('\t',11)
                if len(fields)!=12 or fields[0]!='5' or not fields[11].strip():continue
                x,y,w,h=map(int,fields[6:10])
                meta['word_boxes'].append(dict(text=fields[11],confidence=float(fields[10]),
                    xywh=[x+round(l*im.width),y,w,h]))
    mean=round(sum(scores)/len(scores),2) if scores else None
    weak=sum(x<70 for x in scores)
    meta.update(method='tesseract-tur',confidence=mean,weak_words=weak,words=len(scores),
                dpi=dpi,rotation=a,contrast_adjusted=bool(contrast<185))
    if not scores or mean<85 or weak>.1*len(scores):meta['flags'].append('low_confidence')
    return '\n'.join(parts),meta

OPT=re.compile(r'(?<!\w)([ABCDE©])\s*\)')
TABLE=re.compile(r'(?i)\b(?:tablo\w*|çizelge\w*)\b|[│┌└┼┃]|[|].*[|]|\t|\S {4,}\S')
def separate(body):
    markers=list(OPT.finditer(body))
    if ''.join(m[1] for m in markers).replace('©','C')!='ABCDE':return None
    stem=clean(body[:markers[0].start()])
    opts=[clean(body[m.end():markers[i+1].start() if i<4 else None]) for i,m in enumerate(markers)]
    if not 15<=len(stem)<=8000 or '?' not in stem or not all(opts) or len(set(opts))!=5:return None
    return stem,opts

def parse(pages,info,book,source):
    lines=[]; origins=[]
    for p,txt in sorted(pages.items()):
        for line in txt.splitlines():
            line=line.strip()
            if not line or re.search(r'(?i)M[ÜU]ESS[İI]R.*SORU BANKASI|Hukuku\s*/\s*Metin AYDIN',line):continue
            lines.append(line);origins.append(p)
    text='\n'.join(lines)+'\n'
    offsets=[]; pos=0
    for line in lines: offsets.append(pos);pos+=len(line)+1
    heads=[]
    for i,line in enumerate(lines):
        num=NUM.match(line)
        if not num:continue
        header=None
        for j in range(i-1,max(-1,i-5),-1):
            if NUM.match(lines[j]) or SOL.search(lines[j]) or ANS.search(lines[j]) or OPT.search(lines[j]):break
            y=YEAR.match(lines[j])
            if y and EXAM.search(' '.join(lines[j:i])):
                header=(j,int(y[1]),clean(' '.join(lines[j:i])[y.end(1):]))
                break
        # Also track damaged headers to prevent a later key crossing the boundary.
        if header or re.search(r'(?<!\w)A\)', '\n'.join(lines[i:i+15]).split('Çözüm')[0]) and '?' in '\n'.join(lines[i:i+12]):
            heads.append((i,num,header))
    drafts=[]; review=[]; seen=set(); used=set()
    for k,(i,n,header) in enumerate(heads):
        end=len(lines)
        if k+1<len(heads):
            nxt,_,nh=heads[k+1];end=nh[0] if nh else nxt
        start=offsets[i]+n.end()
        raw=text[start:offsets[end] if end<len(lines) else None]
        p=origins[i];number=int(n[1]); reasons=[]
        sols=list(SOL.finditer(raw))
        if not header or not header[2] or not 1900<=header[1]<=2100: reasons.append('exam_header')
        if len(sols)!=1:reasons.append('solution_boundary')
        body=raw[:sols[0].start()] if sols else raw
        result=separate(body)
        if not result:reasons.append('stem_or_choices')
        tail=raw[sols[0].end():] if sols else ''
        keys=list(ANS.finditer(tail))
        if len(keys)!=1 or INVALID.search(tail) or BONUS.search(tail):reasons.append('answer')
        if keys and ANS.search(body):reasons.append('multiple_keys')
        for sm in sols:used.add(start+sm.start())
        last=origins[end-1] if end>i else p
        if keys and sols:
            last=p
            until=start+sols[0].end()+keys[0].end()
            for j in range(i,end):
                if offsets[j]>=until:break
                last=origins[j]
        region=[info.get(j,{'flags':['missing_page'],'grid':True}) for j in range(p,last+1)]
        reasons.extend(f for m in region for f in m['flags'])
        if any(m.get('method')=='blank' for m in region):reasons.append('page_gap')
        if re.search(r'[\ufffd|¦]|(?<=\w)- +(?=[a-zçğıöşü])',body):reasons.append('damaged_text')
        if result and result[0] in seen: reasons.append('duplicate_stem')
        if result:seen.add(result[0])
        item=dict(page=p,end_page=last,number=number)
        if reasons:
            review.append(dict(**item,reasons=sorted(set(reasons))))
            continue
        _,year,name=header
        stem,opts=result
        solution=tail[:keys[0].start()].strip()
        suspect=bool(TABLE.search(solution) or any(m['grid'] or m.get('cuts') for m in region))
        # Only privately stage plain prose. Never transfer a solution without visual confirmation.
        plain=not suspect and bool(solution) and not re.search(r'[\ufffd|]|(?:\d+\s+){3}',solution)
        topic=next((t for first,t in reversed(book['chapters']) if first<=p),'')
        if not topic:
            review.append(dict(**item,reasons=['chapter']));continue
        row=dict(category=book['category'],topic=topic,source=source,stem=stem,choices=opts,
                 correct=ord(keys[0][1].upper())-65,explanation='',active=False,exam_name=name,
                 exam_year=year,source_page=p,question_type='exam')
        item.update(row=row,solution_status='check_prose' if plain else 'withheld',
                    reasons=['visual_check']+(['marker_©'] if '©' in body else []))
        if plain:item['prose_candidate']=clean(solution)
        drafts.append(item)
    import bisect
    for sm in SOL.finditer(text):
        if sm.start() not in used:
            review.append(dict(page=origins[bisect.bisect_right(offsets,sm.start())-1],reasons=['unmatched_solution']))
    return drafts,review

def process_page(job):
    path,p,model,folder,audit=job
    target=folder/f'{p}-{int(audit)}.json'
    if target.exists():
        try:
            data=json.loads(target.read_text(encoding='utf8'))
            if data['page']==p and 'text' in data and 'meta' in data:return data,True
        except (ValueError,KeyError,TypeError):pass
    with pdfium.PdfDocument(str(path)) as doc:
        page=doc[p-1]
        try:
            text,meta=read(page,model)
            data=dict(page=p,text=text,meta=meta)
            if audit:
                if meta['method']=='text':
                    alt,m=read(page,model,True)
                    data['audit']=dict(text=alt,meta=m)
                else:data['audit']=dict(text=text,meta=meta)
        finally:page.close()
    tmp=target.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    tmp.replace(target)
    return data,False

def batch(args,sha,lo,hi):
    from concurrent.futures import ProcessPoolExecutor
    import importlib.metadata
    os.environ.setdefault('OMP_THREAD_LIMIT','1')
    digest=hashlib.sha256(sha.encode())
    for path in (Path(__file__),Path(__file__).with_name('vision6.py'),args.model/'tur.traineddata'):
        if path.exists():digest.update(path.read_bytes())
    for name in ('tesserocr','pypdfium2','pillow','numpy'):
        try:digest.update(importlib.metadata.version(name).encode())
        except importlib.metadata.PackageNotFoundError:pass
    folder=args.out/'.cache'/digest.hexdigest()
    folder.mkdir(parents=True,exist_ok=True)
    jobs=[(args.pdf,p,args.model,folder,p in args.audit) for p in range(lo,hi+1)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        yield from pool.map(process_page,jobs)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path);ap.add_argument('book');ap.add_argument('out',type=Path)
    ap.add_argument('--source')
    ap.add_argument('--model',type=Path,required=True)
    ap.add_argument('--span',type=int,nargs=2)
    ap.add_argument('--audit',type=int,nargs='+',default=[])
    ap.add_argument('--same-edition',action='store_true')
    ap.add_argument('--workers',type=int,choices=range(1,5),default=2)
    args=ap.parse_args()
    book=json.loads(Path(__file__).with_name('books.json').read_text(encoding='utf8'))[args.book]
    with args.pdf.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    pages={};info={};audit={}
    with pdfium.PdfDocument(str(args.pdf)) as doc:
        if len(doc)!=book['pages'] or sha!=book['sha'] and not args.same_edition:
            ap.error('Confirm matching chapter pagination before using --same-edition')
        lo,hi=args.span or (1,len(doc))
        if not 1<=lo<=hi<=len(doc):ap.error('Invalid range')
    hits=0
    for data,hit in batch(args,sha,lo,hi):
        hits+=hit
        p=data['page']
        pages[p],info[p]=data['text'],data['meta']
        if 'audit' in data:audit[p]=data['audit']
    print('Cached pages:',hits)
    drafts,issues=parse(pages,info,book,args.source or args.pdf.name)
    for p,m in info.items():
        if m['flags'] or not pages[p].strip() and m['method']!='blank':
            issues.append(dict(page=p,reasons=m['flags'] or ['empty_read']))
    args.out.mkdir(parents=True,exist_ok=True)
    for name,obj in [('pages',dict(sha=sha,pages=info)),('audit',audit),('review',issues),
                     ('drafts',drafts),('questions',[d['row'] for d in drafts])]:
        (args.out/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    print(Counter(m['method'] for m in info.values()),len(drafts),len(issues))
if __name__=='__main__':main()

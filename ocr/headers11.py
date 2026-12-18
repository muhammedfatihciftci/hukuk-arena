"""Try exam headers only. Do not infer an exam from adjacent questions."""
from read11 import *
import numpy as np
from verify11 import header,H,canon,BOOKS
def candidates(k,d,nums,api):
    stream=list(lines(d));m=d['meta']
    if not stream:return {}
    p=docs2[k][d['page']-1]
    try:im,_=raster(p,m['dpi'])
    finally:p.close()
    l,t,r,b=m['crop'];y0=round(.043*im.height)
    im=im.crop((round(.025*im.width),y0,round(.973*im.width),b))
    if m['angle']:im=im.rotate(m['angle'],Image.Resampling.BILINEAR,fillcolor=255)
    black=(np.asarray(im)<120)
    ink=black.sum(axis=1);rules=np.flatnonzero(ink>im.width*.48)
    result={}
    for s,y,_ in stream:
        match=re.match(r'^[| ]*(\d{1,3})[.)]',s)
        if not match or int(match[1]) not in nums:continue
        n=int(match[1]);base=t-y0+y
        before=rules[(rules<base+3)&(rules>base-190)]
        if not len(before) or base-before[-1]>52:continue
        end=int(before[-1]);tops=before[(before<end-30)&(before>end-145)]
        if not len(tops):continue
        start=int(tops[-1]);a=start+5;b=end-4
        if b-a<18:continue
        cut=im.crop((0,a,im.width,b))
        bw=black[a:b,:].copy()
        bw[:,bw.mean(axis=0)>.8]=False
        xs=np.flatnonzero(bw.sum(axis=0)>3)
        if len(xs)<40:continue
        cut=ImageOps.expand(cut.crop((int(xs[0]),0,int(xs[-1])+1,cut.height)),10,fill=255)
        api.SetPageSegMode(7 if cut.height<78 else 6)
        api.SetImage(cut);raw=api.GetUTF8Text()
        h=H.match(' '.join(raw.split()))
        if not h or not header(h[2]) or not 1900<=int(h[1])<=2026:continue
        result[str(n)]=dict(year=int(h[1]),title=header(h[2]),confidence=api.MeanTextConf())
    return result
docs2={}
if __name__=='__main__':
 api=tesserocr.PyTessBaseAPI(path='fast',lang='tur',psm=7,oem=1)
 for k in BOOKS:
    docs2[k]=pdf.PdfDocument(k+'.pdf')
    book=get(ROOT/'books.json')[k]
    if hashlib.sha256(Path(k+'.pdf').read_bytes()).hexdigest()!=book['sha']:raise ValueError(k)
    d=Path('out10' if k=='anayasa' else 'OcrGrup2/'+k)
    folder=next((Path('scan9') if k=='anayasa' else Path('batch2')/k).iterdir())
    dest=Path('headers11')/k;dest.mkdir(exist_ok=True,parents=True)
    selected={}
    for x in get(d/'review.json'):
        r=x.get('row')
        if r and (not r.get('exam_year') or not header(r.get('exam_name','')) or 'header_from_layer' in x['flags']):
            selected.setdefault(x['page'],set()).add(x['number'])
    count=0
    for p,ns in selected.items():
        f=dest/f'{p}.json'
        if not f.exists():
            obj=candidates(k,get(folder/f'{p}.json'),ns,api)
            tmp=f.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8');tmp.replace(f)
        count+=len(get(f))
    print(k,len(selected),count,flush=True)

"""Batch reader for boxed one-column question books. Private page cache only."""
from pathlib import Path
import os,hashlib,json,sys,concurrent.futures
os.environ['OMP_THREAD_LIMIT']='1'
import tesserocr,pypdfium2 as pdfium
from PIL import Image,ImageOps,ImageFilter
from belgex9 import raster,layout,read
import numpy as np

def init(pdf,model,root):
    global doc,api,folder,MODEL
    MODEL=model
    folder=root;doc=pdfium.PdfDocument(pdf)
    api=tesserocr.PyTessBaseAPI(path=model,lang='tur',psm=6,oem=1)

def scan(n):
    dest=folder/f'{n}.json'
    if dest.is_file():return n
    page=doc[n-1]
    try:
        layer=page.get_textpage()
        try: native=layer.get_text_bounded()
        finally:layer.close()
        if sum(x.isalpha() for x in native)>=25 and '\ufffd' not in native:
            txt,meta=read(page,MODEL)
            data=dict(page=n,text=txt,meta=meta)
        else:
            im,dpi=raster(page,230)
            thumb=im.copy();thumb.thumbnail((580,900))
            cuts,grid,ink=layout(thumb)
            w,h=im.size
            # Account for alternating margins on the verified edition.
            x0,x1=(.048,.92) if n%2 else (.08,.955)
            y0,y1=.077,.975
            left,top,right,bottom=map(round,(x0*w,y0*h,x1*w,y1*h))
            region=im.crop((left,top,right,bottom))
            if np.percentile(np.asarray(thumb),2)>110:
                region=ImageOps.autocontrast(region,cutoff=(.35,.35))
            small=region.copy();small.thumbnail((550,820))
            def score(a):
                return np.var((np.asarray(small.rotate(a,fillcolor=255))<145).sum(1))
            a=max([0,-.35,.35,-.7,.7,-1.05,1.05,-1.4,1.4],key=score)
            if a and score(a)>score(0)*1.05:region=region.rotate(a,Image.Resampling.BILINEAR,fillcolor=255)
            else:a=0
            api.SetPageSegMode(3 if cuts else 6)
            api.SetImage(region);api.SetSourceResolution(dpi)
            txt=api.GetUTF8Text()
            boxes=[]
            for line in api.GetTSVText(0).splitlines():
                f=line.split('\t',11)
                if len(f)==12 and f[0]=='5' and f[11].strip():
                    boxes.append([*map(int,f[6:10]),round(float(f[10]),1),f[11]])
            data=dict(page=n,text=txt,meta=dict(method='tur',confidence=api.MeanTextConf(),grid=grid,cuts=cuts,dpi=dpi,
                crop=[left,top,right,bottom],angle=a,boxes=boxes))
    finally:page.close()
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8');tmp.replace(dest)
    return n

if __name__=='__main__':
    pdf,model,out=sys.argv[1:4]
    sha=hashlib.sha256(Path(pdf).read_bytes()).hexdigest()
    catalog=json.loads(Path(__file__).with_name('books.json').read_text(encoding='utf8'))
    book=next(b for b in catalog.values() if b['sha']==sha)
    folder=Path(out)/hashlib.sha256((sha+hashlib.sha256((Path(model)/'tur.traineddata').read_bytes()).hexdigest()).encode()+Path(__file__).read_bytes()).hexdigest()
    folder.mkdir(exist_ok=True,parents=True)
    lo=book['chapters'][0][0];hi=book['chapters'][-1][0] if book['chapters'][-1][1] is None else book['pages']+1
    allowed=[n for n in range(lo,hi) if next(row for row in reversed(book['chapters']) if row[0]<=n)[1] and (book['category']!='Milletlerarası Kamu Hukuku' or n>=157)]
    with concurrent.futures.ProcessPoolExecutor(4,initializer=init,initargs=(pdf,model,folder)) as pool:
        for n in pool.map(scan,allowed):
            if n%25==0:print(n,flush=True)

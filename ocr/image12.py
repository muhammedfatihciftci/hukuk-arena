from layout12 import *
from read11 import pdf,raster
from PIL import ImageFilter
@lru_cache(6)
def doc(k):
 if hashlib.sha256(Path(k+'.pdf').read_bytes()).hexdigest()!=get(ROOT/'books.json')[k]['sha']:raise ValueError('Baskı değişmiş')
 return pdf.PdfDocument(k+'.pdf')
@lru_cache(2)
def source(k,p,dpi):
    pg=doc(k)[p-1]
    try:im,res=raster(pg,dpi)
    finally:pg.close()
    a=page(k,p)['meta']['angle']
    if a:im=im.rotate(a,Image.Resampling.BICUBIC,fillcolor=255)
    return im,res
def patch(k,z,dpi=300):
    m=page(k,z['p'])['meta'];l,t,r,b=m['crop'];a,y,c,j=z['box']
    im,res=source(k,z['p'],dpi);s=res/m['dpi']
    box=[max(0,round((l+a-7)*s)),max(0,round((t+y-6)*s)),min(im.width,round((l+c+8)*s)),min(im.height,round((t+j+6)*s))]
    if box[2]<=box[0] or box[3]<=box[1]:raise ValueError('Geçersiz bölge')
    return im.crop(box)
def enhance(im,variant=0):
    a=np.asarray(im);lo,hi=np.percentile(a,[2,94])
    if hi-lo<175 or variant:im=ImageOps.autocontrast(im,cutoff=(.3,.3))
    if variant==1:im=im.filter(ImageFilter.UnsharpMask(radius=1,percent=115,threshold=6))
    if variant==2:im=im.filter(ImageFilter.MedianFilter(3)).point(lambda q:0 if q<165 else 255)
    return ImageOps.expand(im,6,255)
def scale(z,attempt=0):
    h=z['box'][3]-z['box'][1]
    return ([300 if h<46 else 200,400,600][attempt] if h<60 else [200,300,400][attempt])
if __name__=='__main__':
    from engines12 import BelgeX
    from bench12 import norm
    api=BelgeX();scores=[0,0]
    for r in get('lab12/refs.json'):
        k=r['k'];x=next(v for v in records(k) if (v['page'],v['number'])==(r['p'],r['n']))
        z=split(k,x)['stem'][0]
        for i,d in enumerate([200,scale(z)]):
            m=patch(k,z,d);assert m.width>m.height
            pred=api(enhance(m,i))[0];scores[i]+=str(r['n']) in pred[:5]
    for f in Path('lab12').glob('*-1-0.png'):
        im=Image.open(f).convert('L')
        assert enhance(im,2).width>im.width
        white=im.point(lambda q:150+q*.35)
        assert np.std(np.asarray(enhance(white)))>np.std(np.asarray(white))
    print('Number seen before/after',scores)
    assert scores[1]>=scores[0] and scores[1]>=6
    api.close()

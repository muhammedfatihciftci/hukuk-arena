"""Private third reading. Use verified PDF + v10 Turkish geometry. No network."""
import os,sys,hashlib,json,re,concurrent.futures
from pathlib import Path
os.environ['OMP_THREAD_LIMIT']='1'
from PIL import Image,ImageOps
import pypdfium2 as pdf
import tesserocr
from belgex9 import raster
ROOT=Path(__file__).resolve().parent
def get(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def init(model):
 global api,docs
 docs={}
 api=tesserocr.PyTessBaseAPI(path=model,lang='tur',psm=6,oem=1)
def lines(d):
 boxes=d['meta'].get('boxes',[]);off=0
 for s in d['text'].splitlines():
    if not s.strip():continue
    part=boxes[off:off+len(s.split())];off+=len(part)
    if not part or ''.join(w[-1] for w in part)!=''.join(s.split()):return
    yield s.strip(),min(w[1] for w in part),max(w[1]+w[3] for w in part)
def scan(task):
 k,page,src,dst,nums=task
 if dst.exists():return
 d=get(src);m=d['meta'];ll=list(lines(d))
 if m['method']!='tur':return
 if k not in docs:docs[k]=pdf.PdfDocument(k+'.pdf')
 p=docs[k][page-1]
 try:im,_=raster(p,m['dpi'])
 finally:p.close()
 l,t,r,b=m['crop'];pad=min(l,round(im.width*.043))
 im=im.crop((l-pad,t,min(r+pad,im.width),b))
 if m['angle']:im=im.rotate(m['angle'],Image.Resampling.BILINEAR,fillcolor=255)
 spans=[];found=set()
 for i,(s,y,z) in enumerate(ll):
    q=re.match(r'^[ |]*(\d{1,3})[.)、,]',s)
    if q and int(q[1]) in nums:
        end=next((a for v,a,_ in ll[i+1:] if re.match(r'(?i)^[ |.]*[ÇC][oö]z[üu]m',v)),None)
        if not end or end<=z:continue
        found.add(int(q[1]))
        spans.append((max(0,y-int(m['dpi']*.43)),end+1))
    if re.search(r'(?i)cevap\b|cevap[.,:]?[A-E]',s):
        spans.append((max(0,y-6),min(im.height,z+8)))
 if not nums.issubset(found) or not spans:spans=[(0,im.height)]
 combined=[]
 for a,b in sorted(spans):
    if combined and a<=combined[-1][1]+8:combined[-1][1]=max(b,combined[-1][1])
    else:combined.append([a,b])
 out=[]
 for a,b in combined:
    patch=im.crop((0,a,im.width,b));scale=201/m['dpi'] if b-a>90 else 1.28
    patch=ImageOps.expand(patch.resize((round(patch.width*scale),round(patch.height*scale)),Image.Resampling.LANCZOS),12,fill=255)
    api.SetPageSegMode(6 if b-a>90 else 7)
    api.SetImage(patch)
    out.append(dict(y=[a,b],text=api.GetUTF8Text(),confidence=api.MeanTextConf()))
 tmp=dst.with_suffix('.tmp');tmp.write_text(json.dumps(out,ensure_ascii=False),encoding='utf8');tmp.replace(dst)
def tasks(model='fast'):
 cat=get(ROOT/'books.json')
 for k in ('is','ticaret','milletlerarasi','anayasa'):
    review=Path('out10' if k=='anayasa' else 'OcrGrup2/'+k)/'review.json'
    if not review.exists():continue
    if hashlib.sha256(Path(k+'.pdf').read_bytes()).hexdigest()!=cat[k]['sha']:raise ValueError(k)
    cache=Path('scan9' if k=='anayasa' else 'batch2/'+k)
    dirs=[p for p in cache.iterdir() if p.is_dir()]
    if len(dirs)!=1:raise ValueError('Specify one verified page cache')
    cache=dirs[0]
    out=Path('verify11')/k;out.mkdir(exist_ok=True,parents=True)
    sig=hashlib.sha256(Path(__file__).read_bytes()+(Path(model)/'tur.traineddata').read_bytes()+review.read_bytes()+cache.name.encode()).hexdigest()
    manifest=out/'version.txt'
    if manifest.exists() and manifest.read_text()!=sig:raise ValueError('Use a fresh verify11 folder for changed input')
    manifest.write_text(sig)
    pages={}
    for x in get(review):
        n=x['number'];p=x['page']
        if n and (cache/f'{p}.json').exists():pages.setdefault(p,set()).add(n)
        if x['last']!=p and (cache/f"{x['last']}.json").exists():pages.setdefault(x['last'],set())
    for p,ns in sorted(pages.items()):yield k,p,cache/f'{p}.json',out/f'{p}.json',ns
if __name__=='__main__':
 model='fast';work=list(tasks(model))
 if 'pilot' in sys.argv:work=[w for w in work if (w[0],w[1]) in [('is',38),('is',39),('ticaret',17),('ticaret',26),('anayasa',8)]]
 work=[w for w in work if not w[3].exists()]
 print('pages',len(work),flush=True)
 with concurrent.futures.ProcessPoolExecutor(3,initializer=init,initargs=(model,)) as pool:
    for i,_ in enumerate(pool.map(scan,work)):
        if i%50==49:print(i+1,flush=True)

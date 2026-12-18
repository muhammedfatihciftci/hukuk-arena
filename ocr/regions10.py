"""Geometric single-line re-reads, never substitute a predicted letter."""
import sys,os,re,json,hashlib
from pathlib import Path
from PIL import Image,ImageOps,ImageFilter
import pypdfium2 as pdfium
import numpy as np
from belgex9 import raster
os.environ['OMP_THREAD_LIMIT']='1'

def crops(page,data):
    m=data['meta']
    if m.get('method')!='tur':return
    if not re.search(r'[OG©0]\)|[©]|(?<!\w)[OG] |[Iiİl|]{2}|B\).*D\)',data['text']):return
    im,_=raster(page,m['dpi'])
    im=im.crop(m['crop'])
    if m['angle']:im=im.rotate(m['angle'],Image.Resampling.BILINEAR,fillcolor=255)
    boxes=m['boxes']
    offset=0
    for i,line in enumerate(data['text'].splitlines()):
        if not line.strip():continue
        words=line.split()
        if offset+len(words)>len(boxes):break
        sub=boxes[offset:offset+len(words)]
        offset+=len(words)
        if ''.join(b[5] for b in sub)!=''.join(words):return
        if not (re.search(r'(?<!\w)[A-E]\)',line) or re.match(r'^[OG©Cc0][) ]',line)):continue
        if re.search(r'A\).*B\).*C\).*D\).*E\)',line):continue
        if not (re.search(r'[OG©0]\)|[©]|(?<!\w)[OG] |[Iiİl|]{2}',line) or ('B)' in line and 'D)' in line and 'C)' not in line)):continue
        x=min(b[0] for b in sub); y=min(b[1] for b in sub)
        x2=max(b[0]+b[2] for b in sub); y2=max(b[1]+b[3] for b in sub)
        if y2-y>80:continue
        rect=(max(x-6,0),max(y-3,0),min(x2+6,im.width),min(y2+4,im.height))
        small=im.crop(rect)
        small=small.resize((small.width*2,small.height*2),Image.Resampling.LANCZOS)
        yield i,line,rect,ImageOps.expand(small,12,fill=255)

def run(folder,source,model,out,engines):
    import tesserocr
    if 'easy' in engines:
        import easyocr
        easy=easyocr.Reader(['tr','en'],gpu=False,download_enabled=False)
    if 'paddle' in engines:
        from paddleocr import PaddleOCR
        paddle=PaddleOCR(lang='tr',use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False)
    out.mkdir(exist_ok=True,parents=True)
    model_sha=hashlib.sha256((model/'tur.traineddata').read_bytes()).digest()
    with pdfium.PdfDocument(str(source)) as doc,tesserocr.PyTessBaseAPI(path=str(model),lang='tur',psm=7,oem=1) as api:
        for f in sorted(folder.glob('[0-9]*.json'),key=lambda p:int(p.stem)):
            data=json.loads(f.read_text(encoding='utf8'))
            dest=out/f.name
            sig=hashlib.sha256(model_sha+f.read_bytes()+Path(__file__).read_bytes()+str(engines).encode()).hexdigest()
            if dest.exists() and json.loads(dest.read_text(encoding='utf8'))['sig']==sig:continue
            n=data['page'];page=doc[n-1];results=[]
            try:
                for i,line,rect,im in crops(page,data):
                    api.SetImage(im);api.SetSourceResolution(470)
                    alt=api.GetUTF8Text().strip()
                    item=dict(line=i,source=line,rect=rect,tesseract=alt,confidence=api.MeanTextConf())
                    if 'easy' in engines:item['easy']=' '.join(easy.readtext(np.array(im),detail=0))
                    if 'paddle' in engines:item['paddle']=' '.join(t for x in paddle.predict(np.array(im.convert('RGB'))) for t in x['rec_texts'])
                    results.append(item)
            finally:page.close()
            dest.write_text(json.dumps(dict(sig=sig,items=results),ensure_ascii=False),encoding='utf8')

if __name__=='__main__':
    run(*map(Path,sys.argv[1:5]),sys.argv[5:])

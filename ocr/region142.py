"""Private source-only OCR. No network, publishing or inferred repairs."""
from audit141 import DIR, ROOT, KEYS, F, read, save, sha, token, compact
from pathlib import Path
import csv, re, os
from functools import lru_cache
OUT=Path('audit142')
def priority():
    with open(DIR/'oncelik93.csv',encoding='utf-8-sig') as f:
        return {int(x[0]) for x in list(csv.reader(f,delimiter=';'))[1:]}
def select(rows):
    ids=priority()|{x['id'] for x in read(DIR/'split.json')}
    path=OUT/'blind.json'
    if not path.exists():
        roots={compact(x['stem']) for x in rows if x['id'] in ids}
        blind=[]
        for k in KEYS.values():
            a=[q for q in rows if q['k']==k and q['stage'] in ('ready','review') and q['id'] not in ids and q['uid']]
            a.sort(key=lambda q:token(['142',q['uid']]))
            count=0
            for q in a:
                if compact(q['stem']) in roots:continue
                roots.add(compact(q['stem']))
                blind.append({'id':q['id'],'uid':q['uid'],'field':'ABCDE'[int(token(q['uid']),16)%5]})
                count+=1
                if count==10:break
        save(path,blind)
    return ids|{x['id']for x in read(path)}
def run():
    from fields12 import target,patch,enhance,page
    from engine13 import isolate
    from engines12 import BelgeX
    from PIL import ImageOps
    try:import cv2, numpy as np
    except ImportError:cv2=None
    import pypdfium2 as pdf
    from PIL import Image
    rows=read(DIR/'joined.json')
    ids=select(rows)
    books=read(ROOT/'books.json')
    version=token([sha(__file__),sha('fast/tur.traineddata'),cv2.__version__ if cv2 else 'pillow',*[sha(ROOT/s) for s in ('image12.py','fields12.py','engines12.py','engine13.py','layout12.py')]])
    api=BelgeX()
    try:
        for k in KEYS.values():
            h=sha(k+'.pdf')
            if h!=books[k]['sha']:raise ValueError(k)
            doc=pdf.PdfDocument(k+'.pdf')
            data={(x['page'],x['number']):x for x in read(f'result12/{k}/review.json') if 'row'in x}
            for q in sorted(rows,key=lambda r:r['p']):
                if q['id'] not in ids or q['k']!=k or not q['uid']:continue
                p=q['p'];n=int(q['uid'].split('-')[-1]);x=data.get((p,n))
                if not x:continue
                path=OUT/'regions'/(q['uid']+'.json')
                fp=token([version,h,x,[page(k,j) for j in range(p,x['last']+1)]])
                if path.exists() and read(path)['fp']==fp:continue
                result={'fp':fp,'pdf_sha':h,'uid':q['uid'],'engine':'opencv' if cv2 else 'pillow','fields':{}}
                pg=doc[p-1]
                tp=pg.get_textpage()
                try:txt=tp.get_text_range()
                finally:tp.close();pg.close()
                if len(re.findall(r'[a-zA-Zçğıöşü]',txt))>60:
                    result['layer']=txt;save(path,result);continue
                for f in F:
                    try:
                        boxes=target(k,x,f)
                        if not boxes or len(boxes)>24 or any(not p<=z['p']<=x['last'] for z in boxes):continue
                        lines=[]
                        for z in boxes:
                            dpi=360 if z['box'][3]-z['box'][1]<40 else 280
                            im=patch(k,z,dpi).convert('L')
                            if cv2:
                                arr=cv2.createCLAHE(clipLimit=1.5,tileGridSize=(8,2)).apply(np.asarray(im))
                                im=Image.fromarray(arr)
                            s,c=api(enhance(im,1))
                            lines.append(dict(p=z['p'],box=z['box'],dpi=dpi,raw=s,confidence=c))
                        text=isolate(' '.join(v['raw'] for v in lines),f,n)
                        result['fields'][f]=dict(lines=lines,text=text,min_conf=min(v['confidence'] for v in lines))
                    except (KeyError,ValueError,IndexError,StopIteration) as e:
                        result.setdefault('errors',{})[f]=type(e).__name__
                save(path,result)
            doc.close()
            print(k,len(list((OUT/'regions').glob('*.json'))),flush=True)
    finally:api.close()
if __name__=='__main__':run()

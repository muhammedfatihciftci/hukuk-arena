"""Offline only. No network or OCR runtime. Read stored PNGs and recorded line geometry."""
import json,re,hashlib,unicodedata
from pathlib import Path
from collections import Counter
from functools import lru_cache
from PIL import Image
ROOT=Path('arena/ocr');DIR=Path('audit141');OUT=Path('audit143');TARGET=Path('audit145')
BASE=Path('audit146');CACHE=BASE/'local'
F=['stem',*'ABCDE']
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False),encoding='utf8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def plain(t):return ' '.join(unicodedata.normalize('NFC',t).translate(str.maketrans('‘’“”','\'\'""')).split())
def inputs():
    info=read('audit144/run.json')
    if sha(DIR/'snapshot.json')!=info['snapshot'] or sha(OUT/'layout.json')!=info['layout']:raise ValueError('Stale inputs')
    db={q['id']:q for q in read(DIR/'joined.json')}
    snap=read(DIR/'snapshot.json')
    if len(db)!=len(snap) or len(db)!=len(read(DIR/'joined.json')):raise ValueError('Inventory')
    for q in snap:
        if any(db[q['id']][k]!=q[k]for k in ['stem','choices','correct','p','stage']):raise ValueError('Modified question')
    queue=read(TARGET/'prioritized.json')
    if len(queue)!=len({(x['id'],x['field']) for x in queue}):raise ValueError('Duplicate')
    return db,queue
@lru_cache(6)
def page(k,p):
    location=Path('result12')/k/'sayfalar'/f'{p}.png'
    paths=list((Path('scan9') if k=='anayasa' else Path('batch2')/k).glob(f'*/{p}.json'))
    if len(paths)!=1:raise ValueError('Page cache ambiguity')
    meta=read(paths[0])['meta']
    im=Image.open(location).convert('L')
    l,t,r,b=meta['crop'];s=im.width*(.987 if l/r<.03 else (.92 if p%2 else .955))/r
    if meta.get('angle'):
        im=im.rotate(meta['angle'],Image.Resampling.BICUBIC,center=((l+r)*s/2,(t+b)*s/2),fillcolor=255)
    return im,s,l,t,sha(location)
def zones(o,f):
    if f=='stem':return o.get('stem',[])
    result=[];current=None
    for z in o.get('proof',[]):
        text=z.get('retry',z['text'])
        m=re.match(r"^[|.'’‘]*([A-E])\)",text)
        if m:current=m[1]
        if current==f:result.append(dict(z,text=text))
    return result
def lines(o,f):
    uid=o['uid']
    if not uid:return 'unknown',[]
    path=Path('audit142/regions')/(uid+'.json')
    if path.exists():
        data=read(path)
        if data['uid']!=uid:raise ValueError('Region mismatch')
        z=data['fields'].get(f,{}).get('lines',[])
        if z:return 'region142',z
    z=zones(o,f)
    return ('layout143',z) if z else ('unknown',[])
def run():
    CACHE.mkdir(exist_ok=True,parents=True)
    db,q=inputs();layouts={o['id']:o for o in read(OUT/'layout.json')}
    idx=[];counts=Counter()
    for a in sorted(q,key=lambda a:(db[a['id']]['k'],db[a['id']]['p'])):
        i=a['id'];f=a['field'];o=layouts[i];d=db[i]
        if a['uid']!=d['uid'] or o['uid']!=d['uid'] or a['publish'] or o['publish']:raise ValueError('Identity')
        k=d['k'];source,z=lines(o,f)
        res=dict(id=i,uid=d['uid'],field=f,method=source,lines=[],publish=False)
        for j,v in enumerate(z):
            p=v['p'];im,s,l,t,h=page(k,p);x,y,b,e=v['box']
            box=[max(0,round((l+x)*s)-6),max(0,round((t+y)*s)-4),min(im.width,round((l+b)*s)+9),min(im.height,round((t+e)*s)+5)]
            if box[2]<=box[0] or box[3]<=box[1]:raise ValueError('Invalid crop')
            file=CACHE/f'{i}_{f}_{j}.png'
            im.crop(box).save(file)
            res['lines'].append(dict(p=p,box=box,page_sha=h,file=file.name,sha=sha(file),raw=v.get('raw',v.get('text','')),confidence=v.get('confidence')))
        counts[source]+=1;idx.append(res)
    save(BASE/'index.json',idx);print(counts)
if __name__=='__main__':run()

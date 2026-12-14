from read11 import get,lines,ROOT
import json,re,collections,hashlib,sys,time
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageOps
import numpy as np
BOOKS=['anayasa','is','ticaret','milletlerarasi']
@lru_cache(128)
def page(k,p):
 f=next((Path('scan9') if k=='anayasa' else Path('batch2',k)).glob(f'*/{p}.json'),None)
 return get(f) if f else {}
def records(k):return get(f'result11/{k}/review.json')

def column_order(regions,edges):
    return sorted(regions,key=lambda z:(sum(z[0]>=edge for edge in edges),z[1],z[0]))
@lru_cache(160)
def layout(k,p):
    d=page(k,p)
    if not d:return []
    off=0;arr=[];boxes=d['meta'].get('boxes',[])
    for line,y,b in lines(d):
        w=boxes[off:off+len(line.split())];off+=len(w)
        if not w:continue
        arr.append((min(v[0] for v in w),y,max(v[0]+v[2] for v in w),b,line,w,p))
    return column_order(arr,[int(t*(d['meta']['crop'][2]-d['meta']['crop'][0])) for t in d['meta'].get('cuts',[]) if 0<t<1])
def zone(z,kind='line'):
    return dict(p=z[6],box=list(z[:4]),text=z[4],kind=kind)
def segment(seq,n,next_n):
    anchors=[i for i,z in enumerate(seq) if re.match(r'^[| ]*'+str(n)+r'[.)、,]',z[4])]
    if not anchors:return {}
    start=anchors[0]
    stem=[];opts=[];sol=[];keys=[];hdr=[]
    for z in seq[max(0,start-3):start]:
        if re.match(r'^[| (]*19\d\d|^[| (]*20\d\d',z[4]):hdr=[zone(z)]
        elif hdr:hdr.append(zone(z))
    mode='stem'
    for j,z in enumerate(seq[start:]):
        s=z[4]
        if j and (re.search(r'(?i)^(?:[| ]*ŞU DA SORULABİLİR|SORU\s+\d+\s*:)',s)
            or (mode=='solution' and re.match(r'^[| ]*(?:19|20)\d{2}\s*.*(?:KPSS|Hakim|Sınav|Yargı|GYS|Sayıştay|SMMM)',s,re.I))
            or (mode=='solution' and re.match(r'^[ |]*'+str(next_n)+r'\.\s+',s))):break
        if mode=='stem' and re.match(r'^[| ]*A\s*\)',s):mode='choices'
        if re.match(r'(?i)^[ |.]*(?:[ÇC][öo]z[üu]m|cevap)\b',s):mode='solution'
        if mode=='solution':
            sol.append(zone(z))
            if re.search('cevap',s,re.I):keys.append(zone(z,'key'))
        elif mode=='choices':opts.append(zone(z,'option'))
        else:stem.append(zone(z,'premise' if re.search(r'(?:^|\s)[IV]{1,4}[-.)]',s) else 'stem'))
    if not hdr:
        z=seq[start];hdr=[dict(p=z[6],box=[0,max(-80,z[1]-120),z[2],z[1]-5],text='',kind='header_search')]
    return dict(header=hdr,stem=stem,choices=opts,solution=sol,keys=keys)
def split(k,x):
    p=x['page'];n=x.get('number')
    if not n:return {}
    seq=[z for i in range(p,min(x['last'],p+6)+1) for z in layout(k,i)]
    return segment(seq,n,n+1)
def pilot():
    refs=get('lab12/refs.json')
    for r in refs:
        k=r['k'];x=next(v for v in records(k) if (v['page'],v['number'])==(r['p'],r['n']))
        a=split(k,x);print(k,r['n'],[len(v) for v in a.values()])
        assert a['header'] and a['stem'] and a['choices'] and a['solution'] and len(a['keys'])==1
        assert a['keys'][0]['p']==x['last']
    z=lambda x,y,s:(x,y,x+10,y+6,s,[],1)
    seq=column_order([z(90,0,'2. Sağ?'),z(0,10,'A) A'),z(0,0,'1. Sol?'),z(0,20,'Çözüm: Cevap B.'),z(0,40,'ŞU DA SORULABİLİR'),z(0,50,'Cevap D.')],[50])
    assert seq[-1][4]=='2. Sağ?' and len(segment(seq,1,2)['keys'])==1
if __name__=='__main__':pilot()

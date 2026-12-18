"""Read disputed fields only; matching never changes a trusted field."""
from image12 import *
from engines12 import BelgeX
from verify11 import canon,LABELS
import os
def target(k,x,label):
    a=split(k,x)
    if not a or (label!='stem' and not a.get('choices')):
        from difflib import SequenceMatcher
        d=page(k,x['page']);rows=[]
        for w in d['meta']['boxes']:
            if not rows or abs((w[1]+w[3]/2)-np.median([v[1]+v[3]/2 for v in rows[-1]]))>19:
                rows.append([])
            rows[-1].append(w)
        def clean(s):return re.sub(r'\W','',s.casefold())
        ref=clean(([x['row']['stem']]+x['row']['choices'])[LABELS.index(label)])
        alts=[]
        for j in range(len(rows)):
            if label!='stem' and not rows[j][0][5].startswith(label+')'):continue
            for end in range(j+1,min(len(rows),j+14)+1):
                s=' '.join(w[5] for line in rows[j:end] for w in line)
                if len(clean(s))>len(ref)*1.45+10:break
                score=SequenceMatcher(None,clean(s),ref,autojunk=False).ratio()
                if score>.85:alts.append((score,j,end))
        if alts:
            score,j,end=max(alts)
            if not any(b!=j and abs(sc-score)<.03 for sc,b,c in alts):
                return [dict(p=x['page'],box=[max(-52,min(v[0] for v in line)-40) if idx==0 else min(v[0] for v in line),min(v[1] for v in line),max(v[0]+v[2] for v in line),max(v[1]+v[3] for v in line)]) for idx,line in enumerate(rows[j:end])]
        # Locate the unique block using multiple anchor words. Never infer its missing number.
        seq=layout(k,x['page'])
        toks=lambda t:set(re.findall(r'\w{4,}',t.casefold()))
        ref=toks(x['row']['stem'])
        hits=[]
        for j,item in enumerate(seq):
            if re.match(r'^[| ]*A\)',item[4]):
                start=j-1
                while start>=0 and j-start<18:
                    if re.match(r'(?i)^[ |]*\d{3,4}.*(?:kpss|hakim|sınav|yargı|gys|smmm)',seq[start][4]) or 'cevap' in seq[start][4].lower():break
                    start-=1
                body=' '.join(v[4] for v in seq[start+1:j])
                if len(ref&toks(body))>=max(2,len(ref)*.55):hits.append((start+1,j))
        if len(hits)!=1:return []
        i,j=hits[0];end=next((b for b in range(j,len(seq)) if re.match(r'(?i)^[ |.]*[ÇC][öo]z[üu]m',seq[b][4])),len(seq))
        a=dict(stem=[zone(v) for v in seq[i:j]],choices=[zone(v) for v in seq[j:end]])
        if a['stem']:a['stem'][0]['box'][0]=-40
    if label=='stem':return a['stem']
    results=[];current=None
    for z in a['choices']:
        ws=next((w for l,y,r,b,s,w,p in layout(k,z['p']) if y==z['box'][1] and s==z['text']),[])
        marks=[]
        for i,w in enumerate(ws):
            m=re.match(r'^(A|B|C|[©GO]|CO|Cc|GC|D|E)\)',w[5])
            if m:marks.append((i,m[1] if m[1] in 'ABCDE' else 'C'))
        if not marks and current==label:results.append(z)
        for j,(i,key) in enumerate(marks):
            current=key
            if key!=label:continue
            part=ws[i:marks[j+1][0] if j+1<len(marks) else None]
            results.append(dict(z,box=[min(w[0] for w in part),min(w[1] for w in part),max(w[0]+w[2] for w in part),max(w[1]+w[3] for w in part)]))
    if not results and label=='C':
        area=a['choices']
        b=next((i for i,z in enumerate(area) if 'B)' in z['text']),None)
        d=next((i for i,z in enumerate(area) if 'D)' in z['text']),None)
        if b is not None and d is not None and b<=d:
            return area[b:d+1]
    return results
def read_field(api,k,x,f,attempt=0):
    zones=target(k,x,f)
    if not zones:return dict(value='',matched=False,reason='missing_region',confidence=0)
    text=[];conf=[]
    for z in zones:
        im=enhance(patch(k,z,scale(z,attempt)),attempt)
        v,c=api(im);text.append(v);conf.append(c)
    raw='\n'.join(text)
    pat=r'^[| ]*'+str(x['number'])+r'[.,)]\s*[—–-]?\s*' if f=='stem' else r'^'+f+r'\)\s*'
    if f=='C' and 'B)' in raw and 'D)' in raw:
        match=re.search(r'(?<!\w)C\)\s*(.+?)\s*D\)',raw,re.S)
        if match:raw='C) '+match[1]
    m=re.match(pat,raw)
    val=canon(raw[m.end():] if m else raw)
    row=x['row'];ref=([row['stem']]+row['choices'])[LABELS.index(f)]
    return dict(value=val,matched=bool(m and val==canon(ref)),confidence=round(min(conf),3),boxes=[(z['p'],z['box']) for z in zones])
def uid(k,x):return f"{k}-{x['page']}-{x['number']}"
def pending(x):
 return x['prior']=='flagged' and x['audit']['status']=='review' and len(x['audit']['uncertain'])==1
def process(k):
    api=BelgeX();out=Path('fields12');out.mkdir(exist_ok=True)
    ctr=collections.Counter()
    for x in records(k):
        if not pending(x):continue
        f=x['audit']['uncertain'][0];p=out/(uid(k,x)+'.json')
        before=json.dumps(x['row'],sort_keys=True)
        if not p.exists() or not get(p)['value']:
            data=read_field(api,k,x,f)
            tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(dict(data,field=f),ensure_ascii=False),encoding='utf8');tmp.replace(p)
        v=get(p);assert json.dumps(x['row'],sort_keys=True)==before
        ctr['matched' if v['matched'] else 'disputed' if v['value'] else 'unlocated']+=1
    api.close();print(k,ctr,flush=True)
    return sum(ctr.values())
if __name__=='__main__':
 from concurrent.futures import ProcessPoolExecutor
 with ProcessPoolExecutor(2) as ex:assert sum(ex.map(process,BOOKS))==198

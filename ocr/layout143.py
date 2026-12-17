"""Offline page geometry, conservative option isolation, and local line retry."""
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from statistics import median
from router142 import DIR,ROOT,DEST,KEYS,read,save,sha,plain
from layout12 import layout,page,segment
from engines12 import BelgeX
from fields12 import patch,enhance

OUT=Path('audit143')
MARK=re.compile(r"""^[|.'’‘"“”]*([A-E])\)""")
def markers(text):
    return [m[1] for word in text.split() if (m:=MARK.match(word))]
def order(lines):
    if not lines:return [],[]
    left=min(z[0] for z in lines);width=max(z[2] for z in lines)-left
    h=median(z[3]-z[1] for z in lines)
    def key(z):return z[1],z[0]
    if not width or not h:return sorted(lines,key=key),[]
    # Test persistent white gutters in word coordinates. Ignore a single inline A-E row.
    candidates=[]
    for j in range(22,79):
        mid=left+width*j/100;g=max(.6*h,.013*width)
        a=[];b=[];cross=0
        for z in lines:
            if len(markers(z[4]))>=2:continue
            words=z[5]
            if any(w[0]<mid+g and w[0]+w[2]>mid-g for w in words):cross+=1;continue
            for side,ww in [(a,[w for w in words if w[0]<mid]),(b,[w for w in words if w[0]>mid])]:
                if ww and max(w[0]+w[2]for w in ww)-min(w[0]for w in ww)>width*.12:side.append(z[1])
        support=min(len(a),len(b))
        if support>=4 and cross<=max(1,support//3) and min(max(a),max(b))-max(min(a),min(b))>=h*2:
            candidates.append((support-cross,-abs(j-50),mid))
    if not candidates:return sorted(lines,key=key),[]
    mid=max(candidates)[2];bands=[[],[]];result=[]
    def flush():
        for col in bands:result.extend(sorted(col,key=key));col.clear()
    for z in sorted(lines,key=key):
        words=z[5]
        if z[2]<=mid or z[0]>=mid:bands[int(z[0]>=mid)].append(z);continue
        if len(markers(z[4]))>=2 or any(w[0]<mid+.5*h and w[0]+w[2]>mid-.5*h for w in words):
            flush();result.append(z);continue
        for j in range(2):
            ww=[w for w in words if int(w[0]>=mid)==j]
            if ww:bands[j].append(line(ww,z[6]))
    flush()
    return result,[mid]

def line(words,p):
    return (min(w[0]for w in words),min(w[1]for w in words),max(w[0]+w[2]for w in words),
        max(w[1]+w[3]for w in words),' '.join(w[5] for w in words),words,p)

@lru_cache(96)
def ordered(k,p):
    src=layout(k,p)
    d=page(k,p);boxes=d.get('meta',{}).get('boxes',[])
    if sum(len(z[5]) for z in src)!=len(boxes):
        if d.get('text','').split()!=[w[5].strip() for w in boxes]:return [],['uncertain']
        src=[];i=0
        for row in d['text'].splitlines():
            count=len(row.split())
            if count:src.append(line([w[:5]+[w[5].strip()] for w in boxes[i:i+count]],p))
            i+=count
    return order(src)

def pieces(z):
    words=z[5];cuts=[0]
    for j,(a,b) in enumerate(zip(words,words[1:]),1):
        if MARK.match(b[5]) or b[0]-a[0]-a[2]>max(a[3],b[3])*1.48:cuts.append(j)
    return [line(words[a:b],z[6]) for a,b in zip(cuts,cuts[1:]+[len(words)])]

def parse(parts):
    fields={};current=None
    for text in parts:
        if re.search(r'(?i)(?:^|\s)(?:çözüm|cevap|yanıt|soru\s+\d+)\b\s*[:.]',text):return {},'solution'
        for word in text.split():
            m=MARK.match(word)
            if m:
                current=m[1]
                if current in fields or current!='ABCDE'[len(fields)]:return {},'order'
                fields[current]=[]
                word=word[m.end():]
            if not current:return {},'missing_A'
            if word:fields[current].append(word)
    if len(fields)!=5 or not all(fields.values()):return {},'incomplete'
    return {k:' '.join(v)for k,v in fields.items()},None

def isolate(k,zones,api):
    raw=[z['text']for z in zones];base,err=parse(raw)
    proof=[];parts=[];retry=False
    for z in zones:
        matches=[s for s in ordered(k,z['p'])[0] if list(s[:4])==z['box'] and s[4]==z['text']]
        if len(matches)!=1:return {},'location',proof
        row=matches[0];cells=pieces(row)
        inline=len(cells)>1 and len(markers(row[4]))>=1
        if not inline:cells=[row]
        for cell in cells:
            txt=cell[4];b=list(cell[:4])
            rec=dict(p=z['p'],box=b,text=txt)
            if err and not MARK.match(txt) and (inline or re.match(r'^(?:[GO©]|GC|CO|Cc|0)\)',txt)):
                from engine13 import canvas
                from PIL import Image
                img,s,l,t,_=canvas(k,z['p'])
                x,y,r,d=b
                crop=img.crop((round((l+x)*s)-4,round((t+y)*s)-3,round((l+r)*s)+4,round((t+d)*s)+3))
                sample=crop.resize((crop.width*3,crop.height*3),Image.Resampling.LANCZOS)
                retry=True
                new,conf=api(enhance(sample,1))
                rec.update(first=new,first_confidence=conf)
                if not MARK.match(new):
                    im=patch(k,rec,300).convert('L')
                    new,conf=api(enhance(im,1))
                rec.update(retry=new,confidence=conf)
                if MARK.match(new) and len(markers(new))==1:
                    txt=new
                    if not inline and ' ' in cell[4]:txt=new[0]+') '+cell[4].split(' ',1)[1]
                else:return {},'ambiguous_cell',proof+[rec]
            parts.append(txt);proof.append(rec)
    fields,why=parse(parts)
    if retry and not why:why='retry_review'
    return fields,why,proof

def run():
    OUT.mkdir(exist_ok=True)
    routes=read(DEST/'routes.json')
    rows=read(DIR/'joined.json')
    checked={o['id']:o for o in read(DEST/'checked.json')}
    if len(checked)!=len(rows) or any(v['publish'] for v in checked.values()):raise ValueError('Unsafe input')
    results=[];pages={};api=BelgeX()
    try:
        for k in KEYS.values():
            digest=sha(k+'.pdf')
            sources={}
            for x in read(f'result12/{k}/review.json'):
                if 'row' in x:sources.setdefault((x['page'],x['number']),[]).append(x)
            for q in sorted([q for q in rows if q['k']==k],key=lambda q:q['p']):
                uid=q['uid'];p=q['p'];o=dict(id=q['id'],uid=uid,publish=False,status='unmatched')
                results.append(o)
                if not uid or checked[q['id']]['uid']!=uid:continue
                n=int(uid.split('-')[-1]);xs=sources.get((p,n),[])
                if len(xs)!=1:continue
                x=xs[0];seq=[]
                if not p<=x['last']<=p+6:o['status']='range';continue
                for pg in range(p,x['last']+1):
                    key=f'{k}-{pg}';r=routes[key]
                    if r['pdf']!=digest:raise ValueError('PDF changed')
                    if r['method']!='ocr':break
                    lines,edges=ordered(k,pg)
                    pages[key]=dict(edges=edges,lines=len(lines),pdf=digest)
                    if not lines:break
                    seq.extend(lines)
                else:
                    anchors=[j for j,z in enumerate(seq) if z[6]==p and re.match(r'^[| ]*'+str(n)+r'[.)、,]',z[4])]
                    if len(anchors)!=1:o['status']='anchor';continue
                    seq=seq[anchors[0]:]
                    stop=next((j for j,z in enumerate(seq[1:],1) if re.match(r'^[| ]*'+str(n+1)+r'[.)、,]\s+',z[4]) or re.match(r'(?i)^[| .]*(?:[çc]?özüm|cevap|yanıt|[A-E] seçeneği|tablo\s*:|şu da sorulabilir)\b',z[4])),len(seq))
                    a=segment(seq[:stop],n,n+1)
                    if not a or not a['choices'] or not a['stem']:o['status']='boundary';continue
                    fields,why,proof=isolate(k,a['choices'],api)
                    if fields and (len(fields['E'])>450 or re.search(r'(?i)\b(?:seçeneği (?:yanlış|doğru)dır|[çc]?özüm\s*:)|[»•]',fields['E'])):
                        fields={};why='possible_solution'
                    stem=' '.join(z['text']for z in a['stem'])
                    stem=re.sub(r'^[| ]*\d+[.)、,]\s*','',stem)
                    o.update(status=why or 'isolated',stem=a['stem'],proof=proof,fields=fields,
                        stem_equal=plain(stem)==plain(q['stem']),different=[f for f,t in fields.items() if plain(t)!=plain(q['choices']['ABCDE'.index(f)])],
                        multipage=len({z['p']for z in a['stem']+a['choices']})>1,
                        inline=any(len(markers(z['text']))>1 for z in a['choices']))
                    continue
                o['status']='page'
    finally:api.close()
    if len(results)!=len(rows) or len({o['id'] for o in results})!=len(rows):raise ValueError('Scope')
    save(OUT/'pages.json',pages);save(OUT/'layout.json',results)
    summary=dict(code=sha(__file__),total=len(results),pages=len(pages),columns=sum(bool(v['edges'])and v['edges']!=['uncertain']for v in pages.values()),
      status=dict(Counter(o['status']for o in results)),inline=sum(bool(o.get('inline')and o.get('fields'))for o in results),
      across=sum(bool(o.get('multipage')and o.get('fields'))for o in results),
      identical=sum(o['status']=='isolated'and o['stem_equal']and not o['different']for o in results))
    save(OUT/'summary.json',summary);print(summary)
if __name__=='__main__':run()

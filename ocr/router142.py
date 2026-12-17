"""Read-only PDF routing and pixel-assisted review. No inference of missing words."""
from quality142 import DIR,ROOT,OUT,KEYS,read,save,sha,plain,low,F,score,dictionary
from layout12 import layout
from engine13 import canvas
from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher
import numpy as np
import re
import pypdfium2 as pdf

DEST=Path('audit142b')
def route(text,n,images):
    letters=sum(c.isalpha() for c in text)
    invalid=sum(c=='\ufffd' or '\ue000'<=c<='\uf8ff' for c in text)
    if invalid or (n and not letters):return 'check_layer'
    if letters>=60 and len(text.split())>=8:return 'text'
    if images and letters:return 'mixed'
    return 'ocr' if images else ('short_text' if letters else 'inspect')

def inventory():
    books=read(ROOT/'books.json')
    routes={}
    for k in KEYS.values():
        digest=sha(k+'.pdf')
        if digest!=books[k]['sha']:raise ValueError(k)
        doc=pdf.PdfDocument(k+'.pdf')
        try:
            for j in range(len(doc)):
                page=doc[j];tp=page.get_textpage()
                try:
                    n=tp.count_chars();text=tp.get_text_bounded() if n else ''
                    imgs=sum(1 for _ in page.get_objects(filter=[pdf.raw.FPDF_PAGEOBJ_IMAGE]))
                    method=route(text,n,imgs)
                    routes[f'{k}-{j+1}']=dict(method=method,chars=n,images=imgs,pdf=digest,text=text)
                finally:tp.close();page.close()
        finally:doc.close()
    save(DEST/'routes.json',routes)
    return routes

def gaps(image):
    a=np.asarray(image)
    if a.size==0 or a.ndim!=2:return []
    ink=(a<145).any(axis=0)
    pos=np.flatnonzero(ink)
    if len(pos)<2:return []
    return [(int(x+1),int(y-x-1)) for x,y in zip(pos,pos[1:]) if y>x+1]

def candidates(k,p,words,lex):
    if not words:return {}
    im,s,l,t,_=canvas(k,p)
    out={}
    for line in layout(k,p):
        for x,y,w,h,conf,raw in line[5]:
            word=raw.strip('.,;:!?()“”"')
            if word not in words or not word.isalpha() or len(word)<5:continue
            norm=low(word)
            if norm in lex:continue
            box=tuple(round(z*s) for z in (l+x,t+y,l+x+w,t+y+h))
            clip=im.crop(box)
            if min(clip.size)<8:continue
            runs=gaps(clip)
            if not runs:continue
            pos,width=max(runs,key=lambda item:item[1])
            if width<max(5,clip.height*.19):continue
            relative=(pos+width/2)/clip.width
            parts=[]
            for j in range(1,len(word)-1):
                if abs(j/len(word)-relative)>.095:continue
                if (norm[:j] in lex and j>1 or j==1 and word[:2].isupper()) and (norm[j:] in lex or len(norm[j:])>=5):
                    parts.append(j)
            if parts:out.setdefault(word,[]).append(dict(page=p,box=box,gap=width,offset=pos,splits=parts))
    return out

def reasons(t,reads):
    t=plain(t);r=set()
    if re.search(r'[,;][^\s\d]|"(?=[a-zçğıöşü])(?<=[^ ])',t) and re.search(r'[,;]"|\w"\w',t):r.add('quote_spacing')
    if t.count('"')%2:r.add('unpaired_quote')
    if re.search(r'\b[A-ZİÇŞÜÖĞ],[A-ZİÇŞÜÖĞ]\x27',t):r.add('party_separator')
    for s in reads:
        s=plain(s)
        if not s or t==s:continue
        if t.replace(' ','')==s.replace(' ',''):
            if len(s)>len(t):r.add('word_gap')
            continue
        for op,a,b,c,d in SequenceMatcher(None,t,s,autojunk=False).get_opcodes():
            if op=='insert' and 0<a<len(t) and t[a-1].isalpha() and t[a].isspace() and s[c:d].isalpha() and d-c==1:
                r.add('suffix_disagreement')
    return r

def review(routes):
    rows=read(DIR/'joined.json')
    out={a['id']:a for a in read(OUT/'review.json')}
    if set(out)!={q['id'] for q in rows} or sha(DIR/'snapshot.json')!=read(OUT/'stats.json')['snapshot']:raise ValueError('Inventory')
    lex,digest=dictionary([],set())
    cache={}
    for q in sorted(rows,key=lambda q:(q['k'],q['p'])):
        o=out[q['id']];k,p=q['k'],q['p'];uid=f'{k}-{p}'
        if o['uid']!=q['uid']:raise ValueError('Identity')
        o['route']=routes.get(uid,{}).get('method','inspect')
        if uid not in cache and q['uid'] and o['route']=='ocr':
            words=set(re.findall(r'[^\W\d_]+',' '.join(t for a in rows if a['k']==k and a['p']==p for t in [a['stem'],*a['choices']])))
            cache[uid]=candidates(k,p,words,lex)
        for f,t in zip(F,[q['stem'],*q['choices']],strict=True):
            v=o['fields'][f]
            flags=set(v['combined'])|reasons(t,v['reads'].values())
            v['pixels']={w:cache[uid][w] for w in re.findall(r'[^\W\d_]+',t) if w in cache.get(uid,{})}
            if v['pixels']:flags.add('pixel_gap')
            v['combined']=sorted(flags)
            if flags and 'text' not in o['risks']:o['risks'].append('text')
        o['publish']=False
    save(DEST/'review.json',list(out.values()))
    metrics={g:score(read(OUT/(g+'.json')),out)['current'] for g in ['reference120','unseen_gold','final_gold']}
    metrics.update(router=dict(Counter(v['method']for v in routes.values())),code=sha(__file__),dictionary=digest)
    save(DEST/'results.json',metrics)
    print(metrics)
if __name__=='__main__':
    DEST.mkdir(exist_ok=True)
    review(inventory())

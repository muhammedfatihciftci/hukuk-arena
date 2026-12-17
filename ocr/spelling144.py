"""Local Turkish spelling triage. Preserve raw inputs and every existing release block."""
from layout143 import ROOT,DIR,DEST,OUT,read,save,sha,plain,Counter,Path,re
from engine142 import dictionary,low,F
from difflib import SequenceMatcher
from collections import defaultdict
import csv
HERE=Path('audit144')
WORD=r'[^\W\d_]+'
TR=str.maketrans('çğıöşüâîû','cgiosuaiu')
def folded(s):return low(s).translate(TR)
def edits(a,b):
    if not b or a==b:return set()
    if a.replace(' ','')==b.replace(' ',''):return {'spacing'}
    if low(a)==low(b):return {'case'}
    if folded(a)==folded(b):return {'turkish'}
    if re.sub("[' ]",'',a)==re.sub("[' ]",'',b):return {'apostrophe'}
    if re.sub(r'-\s+', '',a)==b or re.sub(r'-\s+', '',b)==a:return {'line_hyphen'}
    tags=set()
    for op,i,j,k,l in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op=='equal':continue
        if op=='insert' and ((i==len(a) and re.fullmatch(r'\s+[\W_]+',b[k:l])) or (i==0 and re.fullmatch(r'[©£O0GC]+\)?\s+',b[k:l]))):
            tags.add('margin');continue
        x,y=a[i:j],b[k:l]
        if op=='insert' and (i==len(a) or i==0) and (re.fullmatch(r"[\W_]*\w{1,2}[\W_]*",y) or re.search(r'(?i)hukuku /|çözüm:',y)) and y!=y.strip():
            tags.add('margin');continue
        if re.search(r'\d',x+y):tags.add('number')
        elif not re.search(r'\w',x+y):tags.add('punctuation')
        elif low(x)==low(y):tags.add('case')
        elif folded(x)==folded(y):tags.add('turkish')
        elif op in ('insert','delete'):
            tags.add(('missing_' if op=='insert' else 'extra_')+('word' if len((x+y).strip())>1 and re.search(r'\s',x+y) else 'letter'))
        else:tags.add('substitution')
    return tags

def review(t,f,v,lex,freq):
    t=plain(t);signals=set(v['combined']);reasons=set()
    candidates=defaultdict(list)
    for src,s in v['reads'].items():
        if s and plain(s)!=t:candidates[plain(s)].append(src)
    variants={s:edits(t,s) for s in candidates}
    for tags in variants.values():reasons.update(tags)
    if re.search(r"\b\d{1,2}[.:]\d\d-\d{1,2}[.:]\d\d\b",t):reasons.add('time_range')
    if re.search(r"\b[A-ZÇĞİÖŞÜ][a-zçğıöşü]+(?:\s+'|' +)[a-zçğıöşü]",t):reasons.add('apostrophe')
    if re.search(r"(?i)[a-zçğıöşü]-\s+[a-zçğıöşü]",t):reasons.add('line_hyphen')
    if re.search(r'(?i)\b(?:veya|ve|ancak|için|ile|göre|yahut|fakat|olarak|çünkü)$',t) or t.endswith(('-',',','(')):reasons.add('fragment')
    if re.search(r'[\ufffd\x00-\x08]|\w[|£©]\w|[bcçdfgğhjklmnprsştvyz]{6}',low(t)):reasons.add('ocr_noise')
    if re.search(r'[a-zçğıöşü][A-ZÇĞİÖŞÜ][a-zçğıöşü]',t):reasons.add('case')
    if re.search(r'\s+[.,;!?]|[a-zçğıöşü][,;][a-zçğıöşü]',t):reasons.add('punctuation')
    if re.search(r'\b(?:[A-ZÇĞİÖŞÜ]\.){1,4}[a-zçğıöşü]{2,}\b',t):reasons.add('apostrophe')
    if re.search(r"(?i)\b(?:kanunu|kanun|anayasa)(?:'?[aneyiı]+)?\s+göze\b",t):reasons.add('context')
    for w in re.findall(WORD,low(t)):
        if len(w)>=7 and 'i' in w and w not in lex and freq[w]<2:
            alt=w.replace('i','ı')
            if alt in lex or any(alt.endswith(end) and alt[:-len(end)]+'mak' in lex for end in ['amaz','amazlar','malı','acak','abilir','mış','arak']):reasons.add('turkish')
    for w in re.findall(WORD,t):
        x=low(w)
        if len(w)>=5 and w[0] in 'ABCDE' and w[1:].islower() and freq[x]<=1 and x not in lex and freq[x[1:]]>=3 and re.search(r"\b[A-E]'",t):
            reasons.add('party_join')
        if len(w)>=5 and freq[x]<=1 and any(freq[x[:j]+mark+x[j+1:]]>=3 for j,ch in enumerate(x) for mark in [{'a':'â','i':'î','u':'û'}.get(ch)] if mark):
            reasons.add('circumflex_variant')
    if re.search(r'\b\d+(?:ay|yıl|gün|hafta|saat)\b',low(t)):reasons.add('duration')
    # Dictionary splits and edge artifacts alone never authorize edits.
    severe=signals-{'dictionary_join','internal_difference','orphan_glyph','word_gap','spacing_conflict'}
    if signals & {'dictionary_join','glued'}:
        for w in re.findall(WORD,low(t)):
            if len(w)>=6 and w not in lex and freq[w]<3 and any(w[:j] in lex and w[j:] in lex for j in range(2,len(w)-1)):
                reasons.add('possible_join')
    strong=reasons-{'margin','possible_join','spacing'}
    if 'spacing' in reasons and any(s.count(' ')>t.count(' ') for s in variants if variants[s]=={'spacing'}):strong.add('spacing')
    if 'possible_join' in reasons or ('dictionary_join' in signals and f=='stem'):strong.add('possible_join')
    # Only an observed space insertion with the corresponding pixel split can be suggested.
    proposed=[]
    for s,src in candidates.items():
        if variants[s]!={'spacing'} or s.count(' ')!=t.count(' ')+1:continue
        for m in re.finditer(WORD,t):
            w=m.group()
            if low(w) in lex or freq[low(w)]>=3:continue
            for box in v['pixels'].get(w,[]):
                for j in box['splits']:
                    at=m.start()+j
                    if t[:at]+' '+t[at:]==s:proposed.append(dict(text=s,sources=src,box=box))
    return dict(previous=sorted(signals),reasons=sorted(reasons),priority=bool(severe or strong),
        variants=[dict(text=s if 'margin' not in tags else None,sources=candidates[s],types=sorted(tags))for s,tags in variants.items()],
        proposal=proposed[0] if len(proposed)==1 and len(variants)==1 else None)

def run():
    HERE.mkdir(exist_ok=True)
    base=DIR/'snapshot.json'
    if sha(base)!=read(Path('audit142/stats.json'))['snapshot']:raise ValueError('Snapshot changed')
    if sha(ROOT/'layout143.py')!=read(OUT/'summary.json')['code']:raise ValueError('Layout changed')
    rows=read(base);old=read(DEST/'checked.json');layouts=read(OUT/'layout.json')
    data={a['id']:a for a in old};geom={o['id']:o for o in layouts}
    if not(len(rows)==len(old)==len(layouts)==len(geom)==len(data)==len({a['id']for a in rows}) and set(data)==set(geom)=={a['id']for a in rows}):raise ValueError('Inventory')
    lex,digest=dictionary([],set())
    freq=Counter(w for q in rows for w in set(re.findall(WORD,low(' '.join([q['stem'],*q['choices']])))))
    results=[];stats=Counter();proposals=[]
    for q in rows:
        i=q['id'];a=data[i];o=geom[i]
        if o['uid']!=a['uid'] or a['publish'] or o['publish']:raise ValueError(i)
        rec=dict(id=i,uid=a['uid'],publish=False,risks=a['risks'],layout=o['status'],fields={})
        for f,t in zip(F,[q['stem'],*q['choices']],strict=True):
            v=a['fields'][f];z=review(t,f,v,lex,freq)
            if f in o.get('fields',{}) and plain(o['fields'][f])!=plain(t):
                z['layout_difference']=sorted(edits(plain(t),plain(o['fields'][f])))
                if z['proposal'] and z['proposal']['text']!=plain(o['fields'][f]):z['proposal']=None
            if o['status']!='isolated' or not a['uid']:z['proposal']=None
            rec['fields'][f]=z
            stats['fields']+=1;stats['previous']+=bool(z['previous']);stats['priority']+=z['priority']
            if z['proposal']:proposals.append(dict(id=i,uid=a['uid'],field=f,original=t,**z['proposal'],publish=False))
        results.append(rec)
    save(HERE/'review.json',results);save(HERE/'spacing.json',proposals)
    stats['records']=len(rows);stats['proposals']=len(proposals)
    save(HERE/'run.json',dict(stats=dict(stats),code=sha(__file__),snapshot=sha(base),dictionary=digest,layout=sha(OUT/'layout.json'),input=sha(DEST/'checked.json')))
    print(stats)
if __name__=='__main__':run()

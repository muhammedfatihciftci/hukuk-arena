"""Separate internal reading conflicts from marginal OCR debris."""
from router142 import *
from audit141 import token
def conflict(t,variants):
    t=plain(t)
    for s in variants:
        s=plain(s)
        if not s or s==t:continue
        for op,a,b,c,d in SequenceMatcher(None,t,s,autojunk=False).get_opcodes():
            if op=='equal':continue
            if op=='insert' and (a==0 or a==len(t)) and re.fullmatch(r'[\W_]*[a-zA-Zâİı]{0,2}[\W_]*',s[c:d]) and not s[c:d].strip().isdigit():continue
            if {t[a:b],s[c:d]}<={'—','–','-'}:continue
            if op=='delete' and t[a:b].isspace():continue
            return True
    return False

def run():
    before=read(DEST/'results.json')
    if sha(ROOT/'router142.py')!=before['code']:raise ValueError('Router changed')
    rows={q['id']:q for q in read(DIR/'joined.json')}
    after={a['id']:a for a in read(DEST/'review.json')}
    if set(rows)!=set(after):raise ValueError('Inventory')
    for i,o in after.items():
        q=rows[i]
        for f,t in zip(F,[q['stem'],*q['choices']],strict=True):
            v=o['fields'][f]
            if conflict(t,v['reads'].values()):
                v['combined'].append('internal_difference')
                if 'text' not in o['risks']:o['risks'].append('text')
        o['publish']=False
    save(DEST/'checked.json',list(after.values()))
    metrics={}
    for p in [OUT/'reference120.json',OUT/'unseen_gold.json',OUT/'final_gold.json',DEST/'sample_gold.json',DEST/'hold_gold.json']:
        if not p.exists():continue
        gold=read(p)
        m=score(gold,after)
        base={a['id']:a for a in read(OUT/'review.json')}
        for i,g in gold.items():
            q=rows[int(i)]
            for f in g['labels']:
                v=base[int(i)]['fields'][f]
                t=q['stem'] if f=='stem' else q['choices'][F.index(f)-1]
                v['combined']=v['combined'] or any(s and plain(t)!=plain(s) for s in v['reads'].values())
        m['wide']=score(gold,base)['current']
        metrics[p.stem]=m
    save(DEST/'comparison.json',dict(code=sha(__file__),groups=metrics))
    for name,m in metrics.items():print(name,m['current']['matrix'],m['wide']['matrix'])
if __name__=='__main__':run()

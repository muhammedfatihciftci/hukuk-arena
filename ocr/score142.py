"""Evaluate frozen predictions using only separately recorded image labels."""
from engine142 import *
def evaluate():
    rows={q['id']:q for q in read(DIR/'joined.json')}
    current={o['id']:o for o in read(OUT/'audit.json')}
    def assess(gold):
        m=[0]*4;before=[0]*4;errors=[];witnessed=correct=0;exact=seen=0
        for i,g in gold.items():
            q=rows[int(i)];o=current[int(i)]
            assert g['uid']==q['uid']==o['uid']
            k,p,_=g['uid'].split('-')
            assert sha(f'result12/{k}/sayfalar/{p}.png')==g['page_sha']
            for f,bad in g['labels'].items():
                v=o['fields'][f]
                t=[q['stem'],*q['choices']][F.index(f)]
                flag=bool(v['flags'])
                for counts,y in [(m,flag),(before,bool(spell(t)))]:
                    counts[(0 if y else 2)+(0 if bad else 1)]+=1
                if flag!=bad:errors.append([i,f,'miss' if bad else 'false_alarm'])
                if f in o['suggestions']:
                    witnessed+=1;correct+=plain(g[f])==plain(o['suggestions'][f])
                if 'region' in v['reads']:
                    seen+=1;exact+=plain(v['reads']['region'])==plain(g[f])
        def metrics(a):
            t,p,n,b=a
            return dict(matrix=a,precision=ratio(t,t+p),recall=ratio(t,t+n),false_alarm=ratio(p,p+b))
        return dict(old=metrics(before),new=metrics(m),errors=errors,spacing_matches=ratio(correct,witnessed),regional_exact=ratio(exact,seen))
    sets={'baseline':read(DIR/'gold.json'),'extended':read(DIR/'extended_gold.json')}
    for f in ('blind_gold','fresh_gold','more_gold','external_gold','final_gold'):
        if (OUT/(f+'.json')).exists():sets[f]=read(OUT/(f+'.json'))
    scores={k:assess(g) for k,g in sets.items()}
    save(OUT/'metrics.json',scores)
    return scores
if __name__=='__main__':print(evaluate())

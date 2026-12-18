"""Join layout evidence to the original snapshot. All proposed changes require review."""
from layout143 import *
from router142 import OUT as PREVIOUS
from difflib import SequenceMatcher
import csv

def report():
    if sha(ROOT/'layout143.py')!=read(OUT/'summary.json')['code']:raise ValueError('Re-run layout')
    if sha(DIR/'snapshot.json')!=read(PREVIOUS/'stats.json')['snapshot']:raise ValueError('Snapshot changed')
    db={q['id']:q for q in read(DIR/'snapshot.json')}
    checked={o['id']:o for o in read(DEST/'checked.json')}
    results=read(OUT/'layout.json')
    if set(db)!=set(checked) or set(db)!={o['id'] for o in results} or len(db)!=len(results):raise ValueError('Inventory')
    proposals=[];counts=Counter();summary=Counter()
    refs=read(PREVIOUS/'reference120.json')
    with open(OUT/'review.csv','w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(['ID','Kaynak','Durum','Kök aynı','Farklı şıklar','Tek satırda birden çok şık','Kanıt engelleri','Yayın'])
        for o in results:
            i=o['id'];q=db[i];old=checked[i]
            if o['uid']!=old['uid'] or o['publish'] or old['publish']:raise ValueError(i)
            flags=set(old['risks'])
            if o['status']!='isolated':flags.add(o['status'])
            if not o.get('stem_equal'):flags.add('stem_check')
            if o.get('different'):flags.add('choice_check')
            if o.get('fields'):
                if set(o['fields'])!=set('ABCDE'):raise ValueError('Missing field')
                summary['five']+=1
                if str(i) in refs:
                    ref=refs[str(i)]
                    if ref['uid']!=o['uid']:raise ValueError('Reference changed')
                    counts['covered']+=1
                    counts['same_five']+=int(all(plain(ref[k])==plain(v)for k,v in o['fields'].items()))
                    for k,t in o['fields'].items():
                        initial=plain(q['choices']['ABCDE'.index(k)])==plain(ref[k])
                        final=plain(t)==plain(ref[k])
                        counts['unchanged_right' if final and initial else 'unchanged_wrong' if not initial and not final else 'better' if final else 'worse']+=1
                if o['different']:
                    proposals.append(dict(id=i,uid=o['uid'],status=o['status'],risks=sorted(flags),publish=False,
                        changes=[dict(field=k,original=q['choices']['ABCDE'.index(k)],reading=o['fields'][k])for k in o['different']]))
            w.writerow([i,o['uid'],o['status'],o.get('stem_equal'),','.join(o.get('different',[])),o.get('inline'),','.join(sorted(flags)),0])
    summary['different']=len(proposals)
    save(OUT/'differences.json',proposals)
    save(OUT/'evaluation.json',dict(summary=dict(summary),reference=dict(counts)))
    print(dict(summary),dict(counts))
if __name__=='__main__':report()

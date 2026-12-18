"""Conservative review queue. No edits or implicit publication."""
from quality142 import OUT, DIR, F, sha, read, save, plain, score

def run():
    stats=read(OUT/'stats.json')
    if sha(DIR/'snapshot.json')!=stats['snapshot']:
        raise ValueError('Snapshot changed')
    rows={q['id']:q for q in read(DIR/'snapshot.json')}
    records={a['id']:a for a in read(OUT/'review.json')}
    if rows.keys()!=records.keys():raise ValueError('Incomplete review')
    queue=[]
    for i,q in rows.items():
        for f,t in zip(F,[q['stem'],*q['choices']],strict=True):
            v=records[i]['fields'][f]
            conflicts=[k for k,s in v['reads'].items() if s and plain(s)!=plain(t)]
            if conflicts:v['combined']=v['combined']+['read_disagreement']
            if v['combined']:queue.append(dict(id=i,field=f,reasons=v['combined'],conflicts=conflicts))
    proposals=[]
    scores={}
    for group in ('reference120','final_gold','unseen_gold'):
        gold=read(OUT/(group+'.json'))
        scores[group]=score(gold,records)['current']
        for i,g in gold.items():
            q=rows[int(i)]
            for f,bad in g['labels'].items():
                if not bad:continue
                t=q['stem'] if f=='stem' else q['choices']['ABCDE'.index(f)]
                same=plain(t)==plain(g[f])
                proposals.append(dict(group=group,id=int(i),uid=g['uid'],page_sha=g['page_sha'],
                    field=f,record=t,printed=g[f],action='inspect_print' if same else 'compare_image',
                    publish=False))
    save(OUT/'triage.json',dict(snapshot=stats['snapshot'],scores=scores,queue=queue))
    save(OUT/'proposals.json',proposals)
    return scores

if __name__=='__main__':print(run())

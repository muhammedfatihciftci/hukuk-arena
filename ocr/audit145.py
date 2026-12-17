"""Apply visual review labels to an offline queue, never to the source database."""
from terms145 import *

def build():
    if read(TARGET/'summary.json')['code']!=sha(ROOT/'terms145.py'):raise ValueError('Stale module')
    db={q['id']:q for q in read(DIR/'snapshot.json')}
    data={a['id']:a for a in read(TARGET/'review.json')}
    labels={};drafts=[];counts=Counter()
    for x in read(TARGET/'visual.json'):
        i=x['id'];f=x['field'];k,p,n=x['uid'].split('-')
        if data[i]['uid']!=x['uid'] or sha(f'result12/{k}/sayfalar/{p}.png')!=x['page_sha']:raise ValueError('Source')
        q=db[i];text=q['stem']if f=='stem' else q['choices'][F.index(f)-1]
        if x['record']!=text or (i,f) in labels or x['publish'] or not data[i]['fields'][f]['alert']:raise ValueError('Field')
        status=x['status']
        if status not in ('different','match','uncertain'):raise ValueError('Label')
        if status=='match' and text!=x['reading']:raise ValueError('Mismatch')
        if status=='different':
            if not x['reading'] or x['reading']==text:raise ValueError('No reading')
            if q['stage'] in ('review','ready'):
                drafts.append(dict(**x,stage=q['stage'],answer_check_required=True,law_check_required=True))
        labels[i,f]=status
    queue=[]
    for o in data.values():
        for f,v in o['fields'].items():
            if not v['alert']:continue
            state=labels.get((o['id'],f),'marker' if v['markers'] else 'disagreement')
            counts[state]+=1
            queue.append(dict(id=o['id'],uid=o['uid'],field=f,stage=o['stage'],state=state,markers=v['markers'],types=v['types'],publish=False))
    rank=['different','uncertain','marker','disagreement','match']
    queue.sort(key=lambda a:(a['stage']=='adapted',rank.index(a['state']),a['id']))
    save(TARGET/'prioritized.json',queue);save(TARGET/'drafts.json',drafts)
    save(TARGET/'answers.json',[dict(id=o['id'],issues=o['issues'],answer=o['answer'],publish=False)for o in data.values()if o['issues']])
    print(counts,len(drafts))
if __name__=='__main__':build()

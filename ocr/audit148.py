"""Run keys148.py then audit148.py from workspace with private review inputs."""
from keys148 import *
import csv

def digest(row):
    return hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def index(rows):
    result={x['id']:x for x in rows}
    if len(result)!=len(rows):raise ValueError('duplicate id')
    return result

def inputs148():
    if sha(DIR/'snapshot.json')!=read('audit147/summary.json')['snapshot']:raise ValueError('snapshot')
    db=index(read(DIR/'snapshot.json'))
    drafts=index(read('audit147/drafts.json'))
    patches=index(read('audit147/patches.json'))
    changed=index(read('audit147/answer_review.json'))
    keys=index(read(DEST/'keys.json'))
    if set(keys)!=set(db) or set(patches)!=set(drafts):raise ValueError('coverage')
    seen=set()
    for i,d in drafts.items():
        q=db[i];p=patches[i]
        if digest(q)!=p['original_sha'] or digest(d)!=p['draft_sha'] or q['correct']!=d['correct']:raise ValueError(i)
        j=q['correct']
        if q['choices'][j]!=d['choices'][j]:
            seen.add(i)
            if changed[i]['new']!=d['choices'][j] or changed[i]['old']!=q['choices'][j]:raise ValueError(i)
    if seen!=set(changed):raise ValueError('changed options')
    db.update(drafts)
    for i,r in keys.items():
        q=db[i]
        if r['selected']!='ABCDE'[q['correct']] or r['priority']!=(i in seen|set(SPECIAL)) or r['draft']!=(i in drafts):raise ValueError(i)
        if r['uid']!=SPECIAL.get(i,q.get('uid',r['uid'])):raise ValueError(i)
    return db,keys

def classify(r):
    letters={h[0] for h in r['hits']}
    if r['book']!=r['selected'] or letters-{r['selected']}:return 'conflict'
    if not letters:return 'unresolved'
    return 'repeated' if len(r['hits'])>1 else 'single'

def evaluate(q,r,review):
    key=classify(r)
    if review and (review['binding']!=digest([q,r]) or review['id']!=q['id']):raise ValueError('stale review')
    visual=review.get('visual') if review else None
    if visual and visual!=r['selected']:key='conflict'
    law='unchecked'
    if review:
        law='review'
        if key in ('single','repeated') and visual==r['selected'] and review['supported'] and review['url'] and review['article']:
            law='selected_supported'
    return dict(**r,key_check=key,legal_check=law,visual=visual,selected_text=q['choices'][q['correct']],binding=digest([q,r]),note=review['note'] if review else '',publish=False)

def audit():
    db,keys=inputs148()
    reviews=index(read(DEST/'legal.json'))
    if set(reviews)!={i for i,r in keys.items() if r['priority']}:raise ValueError('priority')
    rows=[evaluate(db[i],r,reviews.get(i)) for i,r in keys.items()]
    save(DEST/'audit.json',rows)
    save(DEST/'key_review.json',[r for r in rows if r['key_check'] in ('conflict','unresolved')])
    with (DEST/'priority.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(['ID','Kitap-sayfa-soru','Kayıt','Görsel','Anahtar','Dayanak','Madde','Not','Kaynak'])
        for r in rows:
            if r['priority']:
                a=reviews[r['id']]
                w.writerow([r['id'],r['uid'],r['selected'],r['visual'],r['key_check'],r['legal_check'],a['article'],a['note'],a['url']])
    for label,group in [('all',rows),('priority',[r for r in rows if r['priority']]),('drafts',[r for r in rows if r['draft']])]:
        print(label,Counter(r['key_check'] for r in group),Counter(r['legal_check'] for r in group))
if __name__=='__main__':audit()

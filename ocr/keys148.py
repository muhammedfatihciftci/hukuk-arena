"""Local source check. No re-OCR, no database connection."""
from local146 import *
from PIL import ImageDraw
from collections import defaultdict
DEST=Path('audit148')
SPECIAL={5368:'anayasa-82-46',6365:'is-14-7',6366:'anayasa-255-136',6367:'anayasa-11-8',6368:'is-19-15'}
@lru_cache(64)
def lines(k,p):
    paths=list((Path('scan9') if k=='anayasa' else Path('batch2')/k).glob(f'*/{p}.json'))
    if len(paths)!=1:return []
    d=read(paths[0]);a=[];i=0
    for t in d['text'].splitlines():
        count=len(t.split())
        if count:
            w=d['meta']['boxes'][i:i+count];i+=count
            if len(w)!=count:return []
            a.append((p,t.strip(),min(v[1]for v in w),max(v[1]+v[3]for v in w)))
    return a
def locate(k,p,n,end):
    if not p<=end<=p+6:return [],'range'
    if any(not lines(k,pg) for pg in range(p,end+1)):return [],"missing_page"
    seq=[v for pg in range(p,end+1) for v in lines(k,pg)]
    starts=[j for j,v in enumerate(seq)if v[0]==p and re.match(r'^[| ]*'+str(n)+r'[.)、,]',v[1])]
    if len(starts)!=1:return [],'anchor'
    hits=[]
    for v in seq[starts[0]+1:]:
        if re.match(r'^[| ]*'+str(n+1)+r'[.)、,]\s',v[1]):break
        for m in re.finditer(r'(?i)\bcevap[\s:.,–-]*([ABCDE])(?:[’\x27]?d[ıi]r)?\b',v[1]):hits.append([m[1].upper(),*v])
    return hits,'single' if len(hits)==1 else 'multiple' if hits else 'no_key'
def run():
    DEST.mkdir(exist_ok=True)
    db=read(DIR/'joined.json');drafts={a['id']:a for a in read('audit147/drafts.json')}
    ids={a['id']for a in read('audit147/answer_review.json')}|set(SPECIAL)
    results=[];index=defaultdict(list)
    for k in {q['k']for q in db}:
        for x in read(f'result12/{k}/review.json'):index[k,x['page'],x['number']].append(x)
    for q in db:
        i=q['id'];uid=SPECIAL.get(i,q['uid']);k,pg,no=uid.split('-');p=int(pg);n=int(no)
        if k!=q['k'] or p!=q['p']:raise ValueError(i)
        rows=index[k,p,n]
        hints,reason=locate(k,p,n,rows[0]['last'])if len(rows)==1 else ([], 'source')
        results.append(dict(id=i,uid=uid,stage=q['stage'],selected='ABCDE'[q['correct']],book=rows[0].get('answer') if len(rows)==1 else None,
            status=reason,hits=hints,priority=i in ids,draft=i in drafts,publish=False))
    save(DEST/'keys.json',results)
    print(Counter(x['status'] for x in results))
    print([(x['id'],x['book'],x['status'],x['hits'][0][0]if x['hits']else None)for x in results if x['priority'] and (x['status']!='single' or x['hits'][0][0]!=x['selected'])])
if __name__=='__main__':run()

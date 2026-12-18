from rules12 import *
from engines12 import Paddle
def disputed(x):
    a=x['audit']
    return a['status']=='review' and a['uncertain'] and not set(a['issues']).intersection({'invalid','key_conflict','duplicate','duplicate_number','multiple_solutions','year_conflict'})
def retry_one(k,x,api,paddle,limit=3):
    attempts=[];row=x['row']
    for field in x['audit']['uncertain']:
        for i,(model,tag,variant) in enumerate([(api,'field12',1),(paddle,'paddle',0),(api,'field12',2)][:limit]):
            rec=read_field(model,k,x,field,variant)
            rec.update(field=field,engine=tag,attempt=i+1);attempts.append(rec)
            if rec.get('reason')=='missing_region' or (rec['matched'] and rec['confidence']>=.70):break
    return attempts
def process_retry(k):
    dest=Path('retries12');dest.mkdir(exist_ok=True)
    api=BelgeX();paddle=Paddle();cnt=collections.Counter()
    try:
        for x in records(k):
            z=evaluate(k,x)
            if not disputed(z):continue
            f=dest/(uid(k,x)+'.json')
            if not f.exists():
                result=retry_one(k,z,api,paddle)
                tmp=f.with_suffix('.tmp');tmp.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8');tmp.replace(f)
            results=get(f);assert len(results)<=3*len(z['audit']['uncertain'])
            v=evaluate(k,x,extra=results)
            cnt[v['audit']['status']]+=1
            if sum(cnt.values())%50==0:print(k,cnt,flush=True)
    finally:api.close();paddle.close()
    print(k,cnt,flush=True)
def pilot_retry():
    api=BelgeX();p=Paddle()
    try:
        for k in BOOKS:
            x=next(x for x in records(k) if pending(x) and disputed(evaluate(k,x)))
            z=evaluate(k,x);v=retry_one(k,z,api,p)
            assert 1<=len(v)<=3 and evaluate(k,x,extra=v)['row']==z['row']
            print(k,[(m['engine'],m['matched']) for m in v],flush=True)
        class Wrong:
            def __call__(self,img):return 'C) X',.5
        x=next(x for x in records('is') if x['page']==38 and x['number']==35)
        x['audit']['uncertain']=['C']
        assert len(retry_one('is',x,Wrong(),Wrong()))==3
    finally:api.close();p.close()
if __name__=='__main__':
 if 'pilot' in sys.argv:pilot_retry()
 else:
    for k in BOOKS:process_retry(k)

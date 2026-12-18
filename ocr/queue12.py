from retry12 import *
from concurrent.futures import ProcessPoolExecutor,as_completed
import atexit
def init():
 global api,paddle
 api=BelgeX();paddle=Paddle()
 atexit.register(paddle.close);atexit.register(api.close)
def work(task):
 k,z,output=task
 result=retry_one(k,z,api,paddle)
 assert len(result)<=3*len(z['audit']['uncertain'])
 tmp=output.with_suffix('.tmp')
 tmp.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8');tmp.replace(output)
 return len(result)
def queue(limit=0,workers=2):
 start=time.perf_counter()
 sig=hashlib.sha256(b''.join((ROOT/n).read_bytes() for n in ['rules12.py','layout12.py','image12.py','retry12.py','engines12.py','fields12.py','paddle12.cjs'])+b''.join(Path('result11',k,'review.json').read_bytes() for k in BOOKS)).hexdigest()
 dest=Path('retries12');dest.mkdir(exist_ok=True)
 v=dest/'version.txt'
 if v.exists() and v.read_text()!=sig:raise ValueError('New cache directory required')
 v.write_text(sig)
 tasks=[]
 for k in BOOKS:
    rows=[z for x in records(k) if disputed(z:=evaluate(k,x))]
    if limit:rows=rows[:limit]
    for z in rows:tasks.append((k,z,dest/(uid(k,z)+'.json')))
 assert len(set(t[2] for t in tasks))==len(tasks)
 todo=[t for t in tasks if not t[2].exists()]
 print('queued',len(todo),'cached',len(tasks)-len(todo),flush=True)
 n=0;calls=0
 if todo:
    with ProcessPoolExecutor(max_workers=workers,initializer=init) as ex:
        fs={ex.submit(work,t):t for t in todo}
        for future in as_completed(fs):
            calls+=future.result();n+=1;elapsed=time.perf_counter()-start
            if n%20==0 or n==len(todo):
                print('completed',n,'elapsed',round(elapsed),'remaining estimate',round(elapsed*(len(todo)-n)/n),flush=True)
 for _,z,f in tasks:assert get(f)
 return dict(processed=n,cached=len(tasks)-n,seconds=round(time.perf_counter()-start,2),calls=calls)
if __name__=='__main__':
    if 'pilot' in sys.argv:
        a=queue(1,2);b=queue(1,2)
        print(a,b);assert b['cached']==4 and b['calls']==0
    else:print(queue(0,3))

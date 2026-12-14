"""Measure exact full questions and field/key errors on private ground truth."""
from engines12 import *
def norm(s):
 return ' '.join(re.sub(r'\s*-\s*','-',s.replace('’',"'").replace('‘',"'").replace('“','"').replace('”','"').replace('–','-')).split())
def bench(engine,folder=Path('lab12')):
 model=globals()[engine]();stats={};data=[]
 try:
    for r in json.loads((folder/'refs.json').read_text(encoding='utf8')):
        a=stats.setdefault(r['phase'],dict(total=0,full=0,field_errors=0,wrong_key=0,missing_key=0,seconds=0))
        a['total']+=1;start=time.perf_counter()
        pred=[]
        for j,boxes in enumerate(r['lines']):
            t=''
            for i in range(len(boxes)):
                with Image.open(folder/f"{r['k']}-{r['n']}-{j}-{i}.png") as img:
                    s,c=model(img)
                t=(t[:-1] if t.endswith('-') else t+' ')+s
            pred.append(t.strip())
        a['seconds']+=time.perf_counter()-start
        m=re.search(r"(?i)cevap\s*[:.]?\s*([ABCDE])(?:[dDtT][ıiuü]r)?\b",pred[-1])
        key=m[1].upper() if m else None
        err=[j for j in range(6) if norm(pred[j])!=norm(r['ref'][j])]
        a['full']+=int(not err and key==r['ref'][-1]);a['field_errors']+=len(err)
        a['wrong_key']+=int(bool(key) and key!=r['ref'][-1]);a['missing_key']+=int(not key)
        data.append([r['k'],r['n'],err,pred])
 finally:model.close()
 (folder/(engine+'.json')).write_text(json.dumps(dict(metrics=stats,details=data),ensure_ascii=False),encoding='utf8')
 print(engine,stats,flush=True)
if __name__=='__main__':
 import sys
 for e in sys.argv[1:]:bench(e)

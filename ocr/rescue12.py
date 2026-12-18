"""Salvage a missing v10 row only from separately localized complete fields."""
from rules12 import *
from verify11 import parts,audit
from pair10 import chapters
def recover(k,rows):
 if not any(not x.get('row') for x in rows):return rows
 archive=Path('texts.json') if k=='anayasa' else Path('batch2')/(k+'.json')
 if not archive.exists():archive=Path('layer12')/(k+'.json')
 ref=get(archive) if archive.exists() else {}
 if isinstance(ref,list):ref=dict(enumerate(ref,1))
 else:ref={int(p):s for p,s in ref.items()}
 for i,x in enumerate(rows):
    if x.get('row') or not x.get('number') or set(x['errors'])-{'choices','incomplete','stem','boundary'}:continue
    p=x['page'];n=x['number'];end=x['last']
    if not x.get('answer') or not p<=end<=p+6:continue
    nr=rows[i+1]['number'] if i+1<len(rows) else n+1
    reads={}
    texts={'scan':[],'layer':[],'crop':[]}
    for q in range(p,end+1):
        texts['scan'].append(page(k,q).get('text',''));texts['layer'].append(ref.get(q,''))
        f=Path('verify11')/k/f'{q}.json'
        if f.exists():texts['crop'].extend(v['text']+'\n\f\n' for v in get(f))
    for tag,a in texts.items():
        v=parts('\n'.join(a),n,nr)
        if v:reads[tag]=v
    if not any(v['order']=='ABCDE' for v in reads.values()):continue
    values=[]
    for f in LABELS:
        possible=collections.Counter(canon(v['fields'][f]) for v in reads.values() if v['fields'].get(f))
        if not possible:break
        value,count=possible.most_common(1)[0]
        if count<2:break
        values.append(next(v['fields'][f] for v in reads.values() if v['fields'].get(f) and canon(v['fields'][f])==value))
    if len(values)!=6 or not valid_options(values[1:]):continue
    heads={v['head'] for v in reads.values() if v['head']}
    if len(heads)!=1:continue
    year,exam=heads.pop()
    ch=next((v for v in chapters(k,get(ROOT/'books.json')[k]) if v[0]<=p<=v[1]),None)
    if not ch:continue
    y=deepcopy(x);y['errors']=[];y['flags']=['region']
    y['row']=dict(stem=values[0],choices=values[1:],correct='ABCDE'.index(x['answer']),active=False,category=ch[-1],topic=ch[2],source=k+'.pdf',source_page=p,exam_year=year,exam_name=exam,explanation='',question_type='exam')
    a=y['audit']=audit(y,reads)
    a['sources']={tag:dict(year=v['head'][0] if v['head'] else None,keys=v['key'],order=v['order']) for tag,v in reads.items()}
    a['uncertain']=[]
    if a['status']=='candidate' and evaluate(k,y)['audit']['status']=='candidate':
        y['restore11']=True;rows[i]=y
 return rows
if __name__=='__main__':
 for k in BOOKS:
    r=recover(k,records(k));print(k,[(x['page'],x['number']) for x in r if x.get('restore11')],flush=True)

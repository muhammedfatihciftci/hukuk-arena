"""Private PDF Engine 12 runner for registered editions. All outputs are inactive."""
from retry12 import *
from rescue12 import recover
from queue12 import init as init_pool,work
from pair10 import assemble,chapters
from verify11 import audit,parts
from concurrent.futures import ProcessPoolExecutor
import scoped_scan
from belgex9 import read
import shutil,re
CAT=get(ROOT/'books.json')
def atomic(f,value):
 f=Path(f);f.parent.mkdir(parents=True,exist_ok=True)
 tmp=f.with_suffix(f.suffix+'.tmp')
 tmp.write_text(json.dumps(value,ensure_ascii=False),encoding='utf8');tmp.replace(f)
def stage(k,s,done=0,total=0):
 atomic(Path('jobs12')/(k+'.json'),dict(message=s,done=done,total=total))
def cold(k):
 # One isolated workspace per source hash, with no archived question text required.
 bk=CAT[k];src=Path(k+'.pdf')
 if hashlib.sha256(src.read_bytes()).hexdigest()!=bk['sha']:raise ValueError('PDF baskısı farklı')
 base=Path('scan9') if k=='anayasa' else Path('batch2')/k
 folder=base/bk['sha'];folder.mkdir(exist_ok=True,parents=True)
 if len(list(base.iterdir()))!=1:raise ValueError('Önbellek farklı baskıya ait')
 alt=Path('layer12')/k;alt.mkdir(parents=True,exist_ok=True)
 nums=[p for a,b,_,_ in chapters(k,bk) for p in range(a,b+1)]
 stage(k,'Kaynak sayfaları',0,len(nums))
 with ProcessPoolExecutor(2,initializer=scoped_scan.init,initargs=(str(src),'fast',folder)) as pool:
    for j,n in enumerate(pool.map(scoped_scan.scan,nums)):
        if j%5==0:stage(k,'İlk okuma',j+1,len(nums))
 other={};first={}
 for j,n in enumerate(nums):
    a=get(folder/f'{n}.json');first[n]=a['text']
    f=alt/f'{n}.json'
    if a['meta'].get('method')=='tur':
        if not f.exists():
            p=doc(k)[n-1]
            try:txt,_=read(p,'fast',force=True)
            finally:p.close()
            atomic(f,txt)
        other[n]=get(f)
    if j%5==0:stage(k,'İkinci okuma',j+1,len(nums))
 ref=Path('layer12')/(k+'.json');atomic(ref,other)
 # pair10 accepts a directory containing exactly one page-cache folder.
 if k=='anayasa':
    shadow=Path('pair12')/k/bk['sha'];shadow.mkdir(exist_ok=True,parents=True)
    for f in folder.glob('*.json'):shutil.copyfile(f,shadow/f.name)
 rows,unmatched,_=assemble(k,Path('pair12' if k=='anayasa' else 'batch2'),src,ref)
 if not rows:raise ValueError('Soru tespit edilemedi')
 atomic(Path('jobs12')/(k+'-unmatched.json'),unmatched)
 for i,x in enumerate(rows):
    evidence={}
    if 'row' in x:
        for name,layer in [('scan',first),('layer',other)]:
            text='\n'.join(layer.get(p,'') for p in range(x['page'],x['last']+1))
            v=parts(text,x['number'],rows[i+1]['number'] if i+1<len(rows) else x['number']+1)
            if v:evidence[name]=v
    a=x['audit']=audit(x,evidence)
    a['sources']={tag:dict(year=v['head'][0] if v['head'] else None,keys=v['key'],order=v['order']) for tag,v in evidence.items()}
    a['uncertain']=[lab for lab in LABELS if len(a['evidence'].get(lab,[]))<2]
    x['prior']='incomplete' if 'row' not in x else 'flagged' if x['flags'] else 'clean'
 atomic(Path('result11')/k/'review.json',rows)
 return rows
def compile_all(keys,require=False):
 rows={k:recover(k,records(k)) for k in keys}
 neighbors=duplicates([(uid(k,x),x['row']) for k in keys for x in rows[k] if 'row' in x])
 result={}
 for k,items in rows.items():
    processed=[]
    for x in items:
        ident=uid(k,x)
        cache=Path('retries12')/(ident+'.json')
        if require and disputed(evaluate(k,x)) and not cache.exists():raise ValueError('Bekleyen yeniden okuma '+ident)
        extra=get(cache) if cache.exists() else []
        y=evaluate(k,x,neighbors.get(ident,[]),extra)
        y['status11']='incomplete' if x.get('restore11') else x['audit']['status'];a=y['audit']
        if extra and 'row' in y:
            a['vision']={}
            for label in LABELS:
                vs=[z['value'] for z in extra if z['engine']=='paddle' and z['field']==label and z['value']]
                if not vs:continue
                value=([y['row']['stem']]+y['row']['choices'])[LABELS.index(label)]
                a['vision'][label]=vision_dispute(value,vs)
                corrected=spacing(value,{z['engine']:z['value'] for z in extra if z['field']==label and z['confidence']>=.85})
                if corrected!=value:a.setdefault('spacing_hints',{})[label]=corrected
        a['retries']=len(extra)
        if extra:y['retry']=[v['engine']+' · '+v['field']+' · '+v['value'][:1250] for v in extra if v.get('value')]
        if y.get('table'):y.pop('solution_preview',None)
        if 'row'in y:
            assert y['row']['active'] is False
            assert y['row']['category']!='Milletlerarası Kamu Hukuku'
            assert not y.get('table') or not y['row']['explanation']
        if a['status']=='candidate':
            body=' '.join([y['row']['stem']]+y['row']['choices'])
            if re.search(r'(?i)\bbir(?:adi|hukuk|ticari|anonim|işçi|bakan|kimse|ortak|şirket|kişi)\w*\b|\b[A-Z]ülkesin\w*|\bişgünü\b',body):
                a['issues'].append('text')
            if re.search(r'(?i)(?:\s+(?:\.|[a-zçğıöşü]{1,2}[,.]?)$|[!|©<>]|\b(?:pi|ii|uyariama)\b|20\d?[a-z]|[a-z]SMMM)',y['row']['exam_name']):
                a['issues'].append('header_check')
            if any(v!='supported' for v in a.get('vision',{}).values()):
                a['issues'].append('field_check')
            if a['issues']:
                a['status']='review'
                a['score']=min(a['score'],99)
        if a['status']=='candidate':
            assert a['score']==100 and not a['issues'] and answer_ok(y) and valid_options(y['row']['choices'])
        processed.append(y)
    assert len(items)==len(processed)
    result[k]=processed
 return result
def write_book(k,items,visual=True):
    out=Path('result12')/k;out.mkdir(exist_ok=True,parents=True)
    sel=[x['row'] for x in items if x['audit']['status']=='candidate']
    summary=dict(source=CAT[k]['sha'],book=k,total=len(items),status=collections.Counter(x['audit']['status'] for x in items),
        transitions=collections.Counter(x['status11']+' → '+x['audit']['status'] for x in items),
        issues=collections.Counter(i for x in items for i in x['audit']['issues']),attempts=sum(x['audit']['retries'] for x in items))
    atomic(out/'summary.json',summary);atomic(out/'review.json',items);atomic(out/'candidates.json',sel)
    if visual:
        used=set()
        for x in items:
            for n in range(max(x.get('first',8),x['page']-1),min(x.get('limit',474),max(x['page']+1,x['last']))+1):used.add(n)
        (out/'sayfalar').mkdir(exist_ok=True)
        for n in used:
            dest=out/'sayfalar'/f'{n}.png'
            if dest.exists():continue
            f=Path('test11')/k/'sayfalar'/dest.name
            if f.exists():shutil.copyfile(f,dest)
            else:
                p=doc(k)[n-1]
                try:p.render(scale=1080/p.get_width(),grayscale=True).to_pil().convert('L').point(lambda v:255 if v>160 else 0,'1').save(dest)
                finally:p.close()
        cat=next(x['row']['category'] for x in items if 'row'in x)
        data=dict(category=cat,source=k+'.pdf',hash=hashlib.sha256((out/'review.json').read_bytes()).hexdigest(),items=items)
        (out/'records.js').write_text('const pack='+json.dumps(data,ensure_ascii=False)+';',encoding='utf8')
        (out/'index.html').write_text((ROOT/'review12.html').read_text(encoding='utf-8-sig').replace('KITAPADI',cat),encoding='utf8')
    return summary
def process_book(k):
    if k not in CAT:raise ValueError(k)
    stage(k,'Kaynak doğrulanıyor')
    doc(k)
    if not (Path('result11')/k/'review.json').exists():cold(k)
    stage(k,'Alanlar denetleniyor')
    jobs=[]
    dest=Path('retries12');dest.mkdir(exist_ok=True)
    for x in records(k):
        y=evaluate(k,x)
        cache=dest/(uid(k,x)+'.json')
        if disputed(y) and not cache.exists():jobs.append((k,y,cache))
    if jobs:
        with ProcessPoolExecutor(2,initializer=init_pool) as pool:
            for i,_ in enumerate(pool.map(work,jobs)):stage(k,'Alanlar denetleniyor',i+1,len(jobs))
    stage(k,'Son kontroller')
    keys=[v for v in CAT if (Path('result12')/v/'summary.json').exists() or v==k]
    for book,items in compile_all(keys).items():write_book(book,items)
    stage(k,'Tamamlandı',1,1)
if __name__=='__main__':process_book(sys.argv[1])

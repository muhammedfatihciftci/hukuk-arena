"""Evidence-bound 14.7 repair. Local review drafts only, no network or publication."""
from local146 import read,sha,plain,F,DIR,BASE,CACHE,Path,Counter,re
from collections import defaultdict
import json,hashlib,copy,os
from functools import lru_cache
DEST=Path('audit147')
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def write(name,obj):
    path=DEST/name
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    os.replace(tmp,path)
def index(rows,key):
    result={key(a):a for a in rows}
    if len(result)!=len(rows):raise ValueError('Duplicate input')
    return result
def key(a):return a['id'],a['field']
def get(q,f):
    if f not in F:raise ValueError('Unknown field')
    return q['stem'] if f=='stem' else q['choices'][F.index(f)-1]
def put(q,f,t):
    if f=='stem':q['stem']=t
    else:q['choices'][F.index(f)-1]=t
def check_text(s):
    return isinstance(s,str) and bool(s.strip()) and not re.search(r'[\x00-\x08\ufffd]|(?i:\b(?:çözüm|cevap|yanıt)\s*[:.])|(?:^|\s)[A-E]\)',s)
def decide(old,values):
    if any(not check_text(s) for s in values):return None,'invalid'
    normalized={plain(s)for s in values}
    if len(normalized)!=1:return None,'conflict'
    if plain(old) in normalized:return None,'unchanged'
    new=plain(values[-1])
    if new.count('"')%2 or new.count('(')!=new.count(')'):return None,'unbalanced'
    if re.search(r'[a-zçğıöşü]{3,}\. [a-zçğıöşü]',new) and not re.search(r'[a-zçğıöşü]{3,}\. [a-zçğıöşü]',plain(old)):return None,'print_punctuation'
    if new.translate(str.maketrans('âîûÂÎÛ','aiuAİU'))==new and plain(old).translate(str.maketrans('âîûÂÎÛ','aiuAİU'))==new:return None,'accent_loss'
    # Keep the actual witnessed string, not a reconstructed sentence.
    return values[-1],None
def category(a,b):
    if plain(a).replace(' ','')==plain(b).replace(' ',''):return 'spacing'
    if len(a)>len(b)*1.6 and len(a)>80:return 'boundary'
    if re.findall(r'\d+|%|(?<!\w)[IVX]+(?!\w)',a)!=re.findall(r'\d+|%|(?<!\w)[IVX]+(?!\w)',b):return 'numbers_or_premises'
    return 'text'
def apply(base,patches,reverse=False):
    q=copy.deepcopy(base)
    if not patches:return q
    if q['stage'] not in ('ready','review') or q['duplicate']:raise ValueError('Out of scope')
    fields=set()
    for p in patches:
        f=p['field']
        if f in fields or p['id']!=q['id'] or p['publish'] or not check_text(p['new']):raise ValueError('Unsafe patch')
        fields.add(f)
        old,new=p['old'],p['new']
        if reverse:old,new=new,old
        if get(q,f)!=old:raise ValueError('Stale text')
        put(q,f,new)
    if len(q['choices'])!=5 or type(q['correct'])!=int or not 0<=q['correct']<5:raise ValueError('Invalid structure')
    if not reverse and len({plain(s).casefold() for s in q['choices']})!=5:raise ValueError('Ambiguous choices')
    return q
def run():
    DEST.mkdir(exist_ok=True)
    snapshot=DIR/'snapshot.json'
    if sha(snapshot)!=read('audit144/run.json')['snapshot']:raise ValueError('Snapshot changed')
    db=index(read(snapshot),lambda a:a['id'])
    joined=index(read(DIR/'joined.json'),lambda a:a['id'])
    if db.keys()!=joined.keys():raise ValueError('Inventory')
    images=index(read(BASE/'index.json'),key)
    contexts=index(read(BASE/'context.json'),key)
    observed=defaultdict(list);holds=defaultdict(set)
    @lru_cache(None)
    def page(k,p):
        if k not in ('anayasa','is','ticaret','milletlerarasi') or not str(p).isdigit():raise ValueError('Bad locator')
        return sha(Path('result12')/k/'sayfalar'/f'{p}.png')
    def add(a,old,new,version,block=None):
        i,f=key(a);q=db[i];uid=a['uid']
        if q['stage'] not in ('ready','review') or 'adapted_exclude' in a.get('review',[]):holds[i,f].add('adapted');return
        if a.get('publish',False) or not uid or uid!=joined[i]['uid'] or old!=get(q,f):raise ValueError(('Stale evidence',i,f))
        k,p,n=uid.split('-')
        if k!=joined[i]['k'] or int(p)!=q['p'] or not n.isdigit():raise ValueError('Identity')
        h=page(k,p)
        if a.get('page_sha',h)!=h:raise ValueError('Page changed')
        if version in ('14.6','14.7'):
            img=images[i,f];ctx=contexts[i,f]
            if img['uid']!=uid or ctx['uid']!=uid or ctx['record']!=old:raise ValueError('Crop source')
            evidence=[]
            for v in img['lines']:
                name=v['file']
                if Path(name).name!=name or sha(CACHE/name)!=v['sha'] or page(k,v['p'])!=v['page_sha']:raise ValueError('Crop changed')
                evidence.append(name)
            if not evidence:
                if ctx['page_sha']!=h or ctx['context']!=uid+'.png' or not (CACHE/ctx['context']).is_file():raise ValueError('Context')
                evidence=[ctx['context']]
            if a['evidence']!=evidence:raise ValueError('Wrong crop')
            if not img['lines']:
                from local146 import page as canvas
                from PIL import Image
                expected=canvas(k,int(p))[0].copy();expected.thumbnail((830,1600))
                with Image.open(CACHE/evidence[0]) as cached:
                    if cached.size!=expected.size or cached.tobytes()!=expected.tobytes():raise ValueError('Wrong context')
        if block:holds[i,f].add(block);return
        observed[i,f].append(dict(version=version,new=new,uid=uid,page_sha=h))
    for a in read('audit142/proposals.json'):
        add(a,a['record'],a['printed'],'14.2',None if a['action']=='compare_image' else 'printed_error')
    for name in ['audit142b/sample_gold','audit142b/hold_gold','audit144/independent']:
        for i,g in read(name+'.json').items():
            for f,bad in g['labels'].items():
                if not bad:continue
                old=get(db[int(i)],f)
                add(dict(g,id=int(i),field=f),old,g[f],name,'printed_error' if plain(old)==plain(g[f]) else None)
    for a in read('audit143/drafts.json'):add(a,a['original'],a['reading'],'14.3')
    for d in read('audit144/drafts.json'):
        a=d['edit']
        if a['id']!=d['id'] or a['uid']!=d['uid'] or a['text']!=get(d,a['field']) or a['original'].replace(' ','')!=a['text'].replace(' ',''):raise ValueError('Spacing')
        add(a,a['original'],a['text'],'14.4')
    for a in read('audit145/visual.json'):
        if a['status']!='match':add(a,a['record'],a['reading'],'14.5','uncertain' if a['status']=='uncertain' else None)
    for a in read(BASE/'differences.json'):add(a,a['original'],a['source'],'14.6')
    for a in read(DEST/'visual.json'):
        if a['state']!='same':add(a,a['original'],a['source'],'14.7',None if a['state']=='change' else 'printed_error')
    compared={key(x) for x in read(BASE/'differences.json')}
    for a in read(BASE/'observations.json'):
        if (a['id'],a['field']) not in compared and (plain(a['source'])!=plain(a['original']) or re.search(r'\d(?:ay|gün|yıl)',a['source'])):holds[key(a)].add('printed_error')
    for a in read(TARGET_FILE):
        if a['issues']:
            for pair in observed:
                if pair[0]==a['id']:holds[pair].add('unresolved_answer')
    plan=defaultdict(list)
    for (i,f),entries in sorted(observed.items()):
        old=get(db[i],f);value,reason=decide(old,[e['new']for e in entries])
        if reason:holds[i,f].add(reason)
        if db[i]['duplicate']:holds[i,f].add('duplicate')
        if (i,f) in holds:continue
        plan[i].append(dict(id=i,field=f,old=old,new=value,uid=entries[0]['uid'],page_sha=entries[0]['page_sha'],
                            versions=[e['version']for e in entries],kind=category(old,value),publish=False))
    patchlog=[];drafts=[]
    for i,patches in sorted(plan.items()):
        base=db[i]
        try:q=apply(base,patches)
        except ValueError as exc:
            for p in patches:holds[key(p)].add(str(exc))
            continue
        if apply(q,patches,True)!=base:raise ValueError('Reversal failed')
        out={k:q[k] for k in ('id','category','p','stem','choices','correct','title','y','source')}
        out.update(uid=joined[i]['uid'],publish=False,stage='review',held=True,verified=None,fresh=False,
                   prior_stage=base['stage'],issues=sorted(set(base['issues'])|{'text_changed','answer_recheck','law_recheck'}))
        out['held_fields']=[f for (j,f) in holds if j==i]
        drafts.append(out)
        patchlog.append(dict(id=i,original_sha=digest(base),draft_sha=digest(out),changes=patches))
    changes=[p for item in patchlog for p in item['changes']]
    excluded=[dict(id=i,field=f,reasons=sorted(v)) for (i,f),v in sorted(holds.items())]
    stats=dict(inventory=len(db),proposals=sum(map(len,observed.values())),distinct=len(observed),drafts=len(drafts),changes=len(changes),
               kinds=dict(Counter(p['kind']for p in changes)),by_subject=dict(Counter(x['category']for x in drafts)),
               prior_stage=dict(Counter(x['prior_stage']for x in drafts)),held=dict(Counter(s for a in excluded for s in a['reasons'])),
               snapshot=sha(snapshot),code=sha(__file__),rollback=len(patchlog))
    for name,obj in [('patches',patchlog),('drafts',drafts),('held',excluded),('summary',stats)]:write(name+'.json',obj)
    print(stats)
TARGET_FILE='audit145/answers.json'
if __name__=='__main__':run()

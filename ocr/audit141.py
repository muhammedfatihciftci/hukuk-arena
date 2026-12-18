"""Read-only offline quality audit. Never changes input records."""
import json,csv,re,hashlib,time,unicodedata,sys,statistics,random
from pathlib import Path
from difflib import SequenceMatcher
from collections import defaultdict,Counter
from functools import lru_cache
DIR=Path('audit141')
ROOT=Path(__file__).resolve().parent
KEYS={'Anayasa Hukuku':'anayasa','İş Hukuku':'is','Ticaret Hukuku':'ticaret','Milletlerarası Özel Hukuk':'milletlerarasi'}
F=['stem',*'ABCDE']
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def save(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    p=path.with_suffix('.part');p.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8');p.replace(path)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def token(v):return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def plain(s):return ' '.join(unicodedata.normalize('NFC',s).translate(str.maketrans('‘’“”','\'\'""')).split())
def low(s):return plain(s).translate(str.maketrans('İI','iı')).lower()
def compact(s):return re.sub(r'\W','',low(s))
def sim(a,b):return SequenceMatcher(None,compact(a),compact(b),autojunk=False).ratio()
def uid(a):return f"{a['k']}-{a['p']}-{a['n']}"
def prepare():
    rows=read('check835.json');diff=read('diff13.json')
    db=read(DIR/'snapshot.json');assert len(db)==len({q['id'] for q in db})
    pages=defaultdict(list);books=read(ROOT/'books.json');idx={};cache={};blocks={}
    for k in KEYS.values():
        h=sha(k+'.pdf')
        if h!=books[k]['sha']:raise ValueError('Edition mismatch '+k)
        dirs=list((Path('scan9') if k=='anayasa' else Path('batch2')/k).glob('*/'))
        if len(dirs)!=1:raise ValueError('Ambiguous cache')
        cache[k]={'pdf':h,'cache':dirs[0].name,'same_key':dirs[0].name==h,'review':sha('result12/'+k+'/review.json'),'engine':sha(ROOT/'engine13.py')}
        for x in read('result12/'+k+'/review.json'):
            ident=f"{k}-{x['page']}-{x['number']}"
            if 'row'in x:idx[ident]=x
            else:blocks[ident]=x['errors']
    assert len(rows)==len(diff)==len(idx)
    for a,b in zip(rows,diff):
        ident=uid(a);x=idx[ident]
        assert ident==uid(b) and all(a[t]==b[t] for t in ('stem','choices','ans')) and x['row']['stem']==a['stem'] and x['row']['choices']==a['choices']
        a['alts']=dict(b['sources']);a['last']=x['last'];a['title']=x['row']['exam_name'];a['year']=x['row']['exam_year']
        pages[a['k'],a['p']].append(a)
    used=set()
    for q in db:
        k=KEYS[q['category']];q['k']=k
        scores=sorted([(sum(sim(x,y) for x,y in zip([q['stem'],*q['choices']],[a['stem'],*a['choices']]))/6,a) for a in pages[k,q['p']]],key=lambda z:-z[0])
        if not scores or scores[0][0]<.88 or (len(scores)>1 and scores[0][0]-scores[1][0]<.05):
            q['uid']=None;continue
        score,a=scores[0];q['uid']=uid(a);q['match']=score
        used.add(q['uid'])
    for q in db:
        link=read(DIR/'links.json').get(str(q['id'])) if (DIR/'links.json').exists() else None
        if link and not q['uid'] and link.startswith(f"{q['k']}-{q['p']}-") and (link in idx or link in blocks):
            q['uid']=link;used.add(link)
    blocks={ident:errors for ident,errors in blocks.items() if ident not in used}
    save(DIR/'hashes.json',cache)
    save(DIR/'unmatched.json',{'extracted':[uid(a) for a in rows if uid(a) not in used],'incomplete':blocks,'db':[q['id'] for q in db if not q['uid']]})
    return db,{uid(a):a for a in rows}
def tags(q,a):
    t=q['stem'];opts=q['choices'];s=' '.join([t,*opts])
    return [k for k,v in {'roman':re.search(r'\bII[.) -]',t),'split':a['last']>a['p'],'parallel':any(re.search(r'(?m)A\).{1,150}B\)',u) for u in [rawpage(a['k'],a['p'])['text']]),'long':max(map(len,opts))>105,'case':re.search(r'\b[A-Z]\b',s) and q['k']=='ticaret','turkish':len(re.findall('[çğşöüıİ]',s))>.1*len(s),'hidden':not q['issues'] and a['issues'],'table':a['table']}.items() if v]
@lru_cache(16)
def rawpage(k,p):
    f=next((Path('scan9') if k=='anayasa' else Path('batch2')/k).glob(f'*/{p}.json'),None)
    return read(f) if f else {'text':'','meta':{}}
def freeze(db,idx):
    path=DIR/'split.json'
    if path.exists():return read(path)
    rnd=random.Random(141)
    fixed={5371,6001,6002,6003};lab={(r['k'],r['p'],r['n']) for r in read('lab12/refs.json')}
    picked=[];seen=set()
    for k in KEYS.values():
        pool=[q for q in db if q['k']==k and q['uid'] and q['stage'] in ('ready','review')]
        rnd.shuffle(pool);selected=[]
        def add(q,forced=False):
            key=compact(q['stem'])
            if key in seen or q in selected:return
            if any(sim(q['stem'],r['stem'])>.89 or sorted(map(compact,q['choices']))==sorted(map(compact,r['choices'])) for r in picked+selected):return
            seen.add(key);selected.append(q)
        for q in pool:
            a=idx[q['uid']]
            if (q['id'] in fixed or (k,q['p'],a['n']) in lab):add(q,True)
        for stage in ['ready','review']:
            for q in pool:
                if sum(v['stage']==stage for v in selected)>=8:break
                if q['stage']==stage:add(q)
        for q in pool:
            if len(selected)>=30:break
            add(q)
        picked.extend(selected)
    result=[]
    for k in KEYS.values():
        a=[q for q in picked if q['k']==k];avail=[q for q in a if q['id'] not in fixed and (k,q['p'],idx[q['uid']]['n']) not in lab]
        rnd.shuffle(avail);test=[x['id'] for x in avail[:10]]
        for q in a:result.append(dict(id=q['id'],uid=q['uid'],stage=q['stage'],tags=tags(q,idx[q['uid']]),group='holdout' if q['id'] in test else 'dev'))
    save(path,result);return result


# Each observation is a warning, never an automatic edit.
GLUE=set('imza devir devri yetki hakkı hak kanun ilgili ile mahkeme hakim karar mahkemesi işveren işçi sözleşme şirket ortaklık itiraz ticari ticaret banka bankası anonim kamu hizmeti kişi göre hukuk bir iki her arasında içinde arası şirketi mal marka satış satın alması almak yapması etmek olması açma açmak ödeme ücret alışveriş işlem en az fazla oy ay gün hafta yıl saat süresi taraf diğer vergi borcu hapis cezası yetkisi taraflar düzenleme emre yazılı genel hüküm olarak temel üstün tutulur tüzel başvuru kanunu göre ilke geçerli çalışan çalışma hukukuna kanunun madde özel Türk tarafı yurt dışında devlet süre ilgili ilişkin şekil koşulu ortak olma alan ticaret hakkını miras anayasa çoğunluk tarafından kurul kurulması gereği gerekir temyiz edilir tespit sebepleri taraflı avukat adli yargı sayısı kararları edilen sayılı icra iyi niyet'.lower().split())
COMPOUNDS=set('işveren başvuru alışveriş anayasa işyeri işçi emeklilik genelge yargıtay danıştay ilke başbakan yurtsever ilgili ödeme sermaye milletvekili kararname mahkeme işverenin işçinin hizmeti sözleşmesi meclisine kanunun devletin mülkiyet sorumluluk belirli gerekli olacaktır önceki imzalanması uluslararası milletlerarası adliye anayasanın uyuşmazlık kanunu işverenler yönetmelik anayasal'.split())
def spell(s):
    issues=set()
    rules={
     'spacing':r"(?i)\b[A-ZÇŞĞÜÖİa-zçşğıüö]+['’](?:nun|nın|un|ün|na|ne|nda|nde|ndan|nden|ın|in)(?:ilgili|göre|hangi|açık|belirtilen|yer|hükm|sayılan)|\b(?:(?:bir|bu|her|iki|ilk)(?:kişi|hukuk|soru|gün|yıl|ay|işçi|şirket|hak)\w*|tamiki|en(?:az|çok|fazla))\b",
     'entity_join':r'\b(?!Aile\b)[A-ZÇĞİÖŞÜ](?:ile|arasında|ülkesin\w*|bankası|şirketi|[iİ]thalat|[aA]karyakıt|[tT]icaret|[bB]ankası|[iİ]hracat|[oO]yuncak)\b',
     'separated':r'(?i)\b(?:ana yasa|anaya sa|söz leşme|ser maye|tarafın dan|karar name|düzen len|yayımla n|yapıl mas|ara sın|hukuk un|hak kın)\w*',
     'letter_loss':r'(?i)\b\w+(?:mseye|edilemeye|buluna|yapıla|çalışa)\s+(?-i:[A-Z])\s+(?:ülke|şirket|kişi|devlet)\w*|\b(?:büyü millet|incelem:|yayımlaı|borçlar kanunua)\b',
     'encoding':r'�|Ã.|Ä.|Å.|ð|ý|þ|Þ|Ý|Ð|\b(?:oldugu|sirket|asagidaki|yanlistir|tarafindan|degildir|Kanununa gore)\b',
     'case':r'[a-zçşğıüö][A-ZÇŞĞİÜÖ][a-zçşğıüö]|\b[a-zıöüçşğ]+(?:SMMM|KPSS)\b',
     'punct':r'[,;:]{2,}|\s[,;:.](?:\s|$)|[.?!]\s*[?.!]\s*$|[©|<>]|[?!]\s+[a-zçğıöşü]{1,2}$',
     'hyphen':r'[a-zçğıöşü][-–]\s+[a-zçğıöşü]|\w-\s*$',
     'apostrophe':r"\w['’]\s+[a-zçığıöşü]|\s['’](?:da|de|den|dan|nin)\b|['’]{2}",
     'noise':r'[^\W\d_]{29,}|[bcçdfgğhjklmnprsştvyz]{6,}|[a-zçğıöşü]{3}\d{3}|([a-zçğıöşü])\1\1',
     'extra_letter':r'\b\w*(?:lll|nnn|çşm|ııı)\w*\b',
     'leak':r'(?i)çözüm\s*[:.]|cevap\s*[:.-]?\s*[a-e]\b|müessir|çıkmış soru bankası|şu da sorulabilir',
     'foreign':r'(?i)\?\s+\d{1,3}[.)]\s|(?:19|20)\d{2} (?:kpss|sayıştay|smmm) .+\?',
     'mixed_order':r'(?<!\w)[A-E]\)\s+.+(?<!\w)[A-E]\)\s+',
    }
    for name,pat in rules.items():
        if re.search(pat,s):issues.add(name)
    for w in re.findall('[a-zçğıöşü]{5,}',low(s)):
        if w in COMPOUNDS:continue
        if any(w[:i] in GLUE and w[i:] in GLUE and w[i:] not in {'ay','iş','oy','az','en'} for i in range(2,len(w)-1)):issues.add('glued')
    return issues
def markers(s):
    patterns={'polarity':r'\b(?:değil\w*|yanlış\w*|doğru\w*|\w+(?:maz|mez|mıyor|mayan|meyen|mamaktadır|memektedir))\b',
    'scope':r'\b(?:yalnızca|yalnız|sadece|ancak|en az|en fazla|en çok|tümü|hiçbir)\b',
    'duration':r'\b(?:gün|hafta|ay|yıl|saat|dakika|süre)(?:lük|lık|lik|dır|dir|dan|den|da|de|si|ler|lar)?\b',
    'number':r'%?\d+(?:[.,/]\d+)*%?',
    'law':r'\d+ sayılı|(?:madde|m\.)\s*\d+|\d+\.\s*madde',
    'term':r'\b(?:tahkim|temyiz|istinaf|tacir|kusur|iptal|butlan|devir|tescil|rehin|süreli|süresiz|müteselsil|mütemerrit|iyiniyet|muvazaa|konkordato|ciro|senet)\b'}
    out={k:re.findall(p,low(s)) for k,p in patterns.items()}
    out['roman']=re.findall(r'\b[IVX]{1,6}\b',s)
    out['person']=re.findall(r'\b[A-HJ-UWYZ]\b',s)
    return out
def diff(s,t):
    a,b=markers(s),markers(t)
    z={k for k in a if a[k]!=b[k]}
    if plain(s)==plain(t):return z
    if compact(s)==compact(t):z.add('space_or_punctuation')
    else:
        table=str.maketrans('ıüçöşğâîû','iucosgaiu')
        if low(s).translate(table)==low(t).translate(table):z.add('turkish')
        if len(s.split())<len(t.split()):z.add('missing_word_candidate')
        if abs(len(s)-len(t))==1:z.add('letter_delta')
        if low(s)==low(t):z.add('case_delta')
    return z or {'other_text'}
def cache_status(k,v):
    model=Path('fast/tur.traineddata')
    if not model.exists():return 'unknown_model'
    if v['same_key']:return 'edition_only'
    for file in ('bookscan.py','scoped_scan.py'):
        src=(ROOT/file).read_bytes().replace(b'\r\n',b'\n')
        for b in (src,src.replace(b'\n',b'\r\n')):
            if hashlib.sha256((v['pdf']+sha(model)).encode()+b).hexdigest()==v['cache']:return 'verified_'+file
    return 'unresolved_version'
def classify(q,a,prior,visual):
    s=q['stem'];key='ABCDE'[q['correct']] if type(q['correct'])==int and 0<=q['correct']<5 else '?'
    fields=dict(zip(F,[s,*q['choices']]))
    issues={f:sorted(spell(t)) for f,t in fields.items()}
    issues.update(premises=[],answer=[],title=sorted(spell(q['title'] or '')),year=[],page=[],number=[])
    if not q['title']:issues['title'].append('empty')
    if not q['y'] or not 1900<=q['y']<=2026:issues['year'].append('year')
    if '?' not in s or len(s)<12:issues['stem'].append('incomplete')
    if len(set(q['choices']))!=5:issues['answer'].append('options')
    roman=set(re.findall(r'\b[IVX]+\b',' '.join(q['choices'])))
    if roman-set(re.findall(r'\b[IVX]+\b',s)) and any(len(r)>1 for r in roman):issues['premises'].append('roman_missing')
    reasons=[];signals=set();delta={};stages=[];ev=q['evidence'] or ''
    if not q['p'] or not q['source']:issues['page'].append('missing_source')
    if not q['uid']:issues['number'].append('unlinked')
    if q['duplicate']:reasons.append('duplicate_review')
    if q['reports']:reasons.append('reported')
    if not q['fresh'] or (q['verified'] and q['score']<100 and not q['issues']):reasons.append('review_stale')
    if a:
        if a['last']>a['p']:signals.add('continuation')
        if a['table']:signals.add('table')
        if a['u']:signals.add('weak_field')
        if 'choices' in a['issues']:signals.add('order_warning')
        if q['y']!=a['year']:signals.add('year_diff')
        if a['ans']!=key:
            issues['answer'].append('key_conflict')
            if roman!=set(re.findall(r'\b[IVX]+\b',' '.join(a['choices']))):issues['premises'].append('roman_conflict')
            for letter,left,right in zip('ABCDE',q['choices'],a['choices']):
                if plain(left)!=plain(right):issues[letter].append('choice_conflict')
        if a['ans']!=key or sum(v[2]==[key] for v in a['sources'])<2:reasons.append('key_evidence')
        for f,original in zip(F,[a['stem'],*a['choices']]):
            current=fields[f];alts=[v[f] for v in a['alts'].values() if v.get(f)]
            d=sorted(set().union(*(diff(current,v) for v in alts)))
            if d:delta[f]=d
            if current!=original:stages.append(f)
            if len(alts)>1 and len(set(alts))<len(alts):signals.add('same_text_not_independent')
        if 'mixed_order' in issues['stem'] or any('mixed_order'in t for t in issues.values()):signals.add('column_mix')
        if 'table' in signals and any('leak' in t or 'punct' in t for t in issues.values()):signals.add('table_risk')
    if q['id'] in visual:reasons.append('confirmed_difference')
    if not a:signals.add('manual_source_only')
    if a and 'choices' in a['issues']:signals.add('option_order_check')
    if any(issues.values()) or q['issues']:reasons.append('text_alert')
    if 'order_warning' in signals:reasons.append('layout')
    if 'year_diff' in signals:reasons.append('source_evidence')
    if not ev and (not a or 'weak_field' in signals or set(a['issues'])&{'exam','header_check','number_check','critical_check','roman','text'}):reasons.append('source_evidence')
    if not ev:reasons.append('missing_signoff')
    if not re.search(r'(?i)\bm(?:d)?\. *\d+|madde|mevzuat\.gov|anayasa\.gov',ev):reasons.append('law_evidence')
    if q['held']:reasons.append('technical_hold')
    reasons=list(dict.fromkeys(reasons))
    if q['stage']=='review' and not reasons:reasons.append('other')
    if q['stage']=='ready' and any(issues.values()):signals.add('possible_false_negative')
    if prior and set(prior['prior'])-set(prior['issues']):signals.add('recheck_old_warning')
    return dict(id=q['id'],subject=q['category'],source=q['uid'],stage=q['stage'],primary=reasons[0] if reasons else q['stage'],blocks=reasons,flags=issues,signals=sorted(signals),variants=delta,changed=stages,db_issues=q['issues'],old=prior['issues'] if prior else [],held=q['held'],law_evidence='law_evidence' not in reasons,key=key,answer_source=a['ans'] if a else None)


def distance(a,b):
    if a==b:return 0
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        col=[i]
        for j,y in enumerate(b,1):col.append(min(col[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=col
    return row[-1]
def ratio(n,d):return [n,d,round(100*n/d,3) if d else None]
def accuracy(pairs):
    ch=chars=words=wd=tr=trn=exact=0
    for s,t in pairs:
        s,t=plain(s),plain(t)
        exact+=s==t;ch+=distance(s,t);chars+=len(s);wd+=distance(s.split(),t.split());words+=len(s.split())
        f=lambda v:sum(c in 'İıĞğÜüÖöŞşÇç' for c in v)
        trn+=f(s)
        for a,b,n in SequenceMatcher(None,s,t,autojunk=False).get_matching_blocks():tr+=f(s[a:a+n])
    return dict(CER=ratio(ch,chars),WER=ratio(wd,words),TR=ratio(tr,trn),exact=ratio(exact,len(pairs)))
def measure(db,split,gold,group):
    ref={s['id']:s for s in split if group=='all' or s['group']==group}
    rows=[q for q in db if q['id'] in ref]
    pairs=[];tp=tn=fp=fn=0;stats=defaultdict(list);missing=[]
    for q in rows:
        g=gold.get(str(q['id']),{});pred=dict(zip(F,[q['stem'],*q['choices']]))
        if q['uid']!=ref[q['id']]['uid']:raise ValueError('source changed')
        for f,v in pred.items():
            if f not in g:continue
            t=g[f];pairs.append((t,v))
            if f=='stem':stats['root'].append(plain(t)==plain(v))
            if f not in g.get('labels',{}):continue
            flag=bool(spell(v));bad=g['labels'][f]
            if flag and bad:tp+=1
            elif bad:fn+=1
            elif flag:fp+=1
            else:tn+=1
        if 'key' in g:stats['key'].append(g['key']=='ABCDE'[q['correct']])
        if all(f in g for f in F[1:]):
            stats['five'].append(all(plain(g[f])==plain(pred[f]) for f in F[1:]))
            if 'stem' in g and 'key' in g:stats['full'].append(stats['five'][-1] and stats['root'][-1] and stats['key'][-1])
        if not all(f in g for f in F+['key']):missing.append(q['id'])
    return dict(total=len(ref),unseen=len(ref)-len(rows),partial=missing,**accuracy(pairs),
        precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),false_positive=ratio(fp,fp+tn),matrix=[tp,fp,fn,tn],
        **{f:ratio(sum(stats[f]),len(stats[f])) for f in ('root','five','full','key')})
def lab():
    refs=read('lab12/refs.json');gold=read(DIR/'gold.json')
    links={r['uid']:str(r['id']) for r in read(DIR/'split.json')};out={}
    for name in ['BelgeX','Paddle','Easy']:
        data=read('lab12/'+name+'.json');pairs=[];hit=answers=0
        for ref,(k,n,_,result,*rest) in zip(refs,data['details']):
            assert k==ref['k'] and n==ref['n']
            g=gold[links[uid(ref)]]
            matched=re.search(r"(?i)cevap\s*[:. -]*([a-e])(?:[dt][ıiuü]r)?\b",result[6])
            key=bool(matched and matched[1].upper()==g['key']);answers+=key
            p=[(g[f],result[i])for i,f in enumerate(F)]
            pairs.extend(p);hit+=key and all(plain(a)==plain(b) for a,b in p)
        out[name]=dict(**accuracy(pairs),full=ratio(hit,len(refs)),key=ratio(answers,len(refs)),seconds=sum(x['seconds'] for x in data['metrics'].values()))
    return out
def write_csv(name,head,rows):
    with (DIR/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';');w.writerow(head)
        for row in rows:w.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','-','+','@')) else v for v in row])
def run():
    start=time.perf_counter();db,idx=prepare();split=freeze(db,idx)
    cache={k:cache_status(k,v) for k,v in read(DIR/'hashes.json').items()}
    gold=read(DIR/'gold.json');visual=read(DIR/'observations.json')
    confirmed={int(i) for i,v in visual.items() if v.get('bad')}
    for i,gold_row in gold.items():
        k,p,n=gold_row['uid'].split('-')
        if sha(f'result12/{k}/sayfalar/{p}.png')!=gold_row['page_sha']:raise ValueError('reference image changed '+i)
    prior={x['id']:x for k in KEYS.values() for x in read('result13/'+k+'/review.json')}
    output=[];dur=[];version=sha(Path(__file__))
    for q in db:
        t=time.perf_counter();a=idx.get(q['uid']);v=prior.get(q['uid'])
        fp=token([version,q,a,v,visual.get(str(q['id'])),cache[q['k']]])
        p=DIR/'cache'/f"{q['id']}.json"
        if p.exists() and (c:=read(p)).get('fp')==fp:item=c['item']
        else:
            item=classify(q,a,v,confirmed)
            if not cache[q['k']].startswith('verified'):item['signals'].append('cache_version_unconfirmed')
            item['visual']=visual.get(str(q['id']),{})
            save(p,dict(fp=fp,item=item))
        output.append(item);dur.append(time.perf_counter()-t)
    pairs=defaultdict(list)
    for q in db:pairs[compact(q['stem'])].append(q)
    for o,q in zip(output,db):
        neighbors=[v for v in pairs[compact(q['stem'])] if v['id']!=q['id']]
        if q['duplicate'] and neighbors and all(sorted(map(compact,q['choices']))!=sorted(map(compact,v['choices'])) for v in neighbors):
            o['signals'].append('same_root_different_options')
        if q['uid'] and q['uid'] in idx:
            a=idx[q['uid']]
            if a['year']!=q['y']:o['flags']['year'].append('source_year_disagreement')
            if not Path(f"result12/{q['k']}/sayfalar/{q['p']}.png").exists():o['flags']['page'].append('missing_image')
    save(DIR/'audit.json',output)
    write_csv('fields.csv',['ID','Ders','Kaynak','Durum','Ana engel','Tüm engeller','İşaretler','DB uyarısı','Görsel bulgu','Kayıt anahtarı','OCR anahtarı','Değişenler',*F,'premises','answer','title','year','page','number','Okuma farkları'],
        ([o['id'],o['subject'],o['source'],o['stage'],o['primary'],' / '.join(o['blocks']),' / '.join(o['signals']),' / '.join(o['db_issues']),o['visual'].get('note',''),o['key'],o['answer_source'],','.join(o['changed']),*[' / '.join(o['flags'].get(f,[]))for f in F+['premises','answer','title','year','page','number']],json.dumps(o['variants'],ensure_ascii=False)] for o in output))
    subjects={}
    for sub in [*KEYS,'ALL']:
        records=[o for o in output if sub=='ALL' or o['subject']==sub]
        ready=[o for o in records if o['stage']=='ready'];wait=[o for o in records if o['stage']=='review']
        eligible=ready+wait
        subjects[sub]=dict(total=len(records),ready=ratio(len(ready),len(eligible)),verified_alert=[x['id'] for x in ready if any(x['flags'].values()) or x['id'] in confirmed],pending=len(wait),empty=sum(not o['db_issues'] for o in wait),empty_primary=Counter(o['primary'] for o in wait if not o['db_issues']),primary=Counter(o['primary'] for o in wait),secondary=Counter(t for o in wait for t in o['blocks']),previous_clear=sum(not o['old'] or o['old']==['law_review'] for o in wait),law_evidence=ratio(sum(o['law_evidence'] for o in eligible),len(eligible)),strict_candidate=sum((not o['old'] or o['old']==['law_review']) and set(o['blocks'])<={'missing_signoff','law_evidence','technical_hold'} for o in wait),only_signoff=sum(set(o['blocks'])<={'missing_signoff','law_evidence','technical_hold'} for o in wait),text_signal=sum(any(o['flags'].values())for o in wait),ocr_only=sum(set(o['blocks'])<={'text_alert','layout'} for o in wait))
    save(DIR/'subjects.json',subjects)
    elapsed=time.perf_counter()-start
    pg=len({(q['k'],q['p']) for q in db})
    stats={'version':version,'cache':cache,'snapshot':sha(DIR/'snapshot.json'),'split':sha(DIR/'split.json'),'gold':sha(DIR/'gold.json'),'subjects':subjects,'metrics':{g:measure(db,split,gold,g) for g in ['dev','holdout','all']},'bench':lab(),'timing':{'analysis_seconds':elapsed,'questions':len(db),'start_pages':pg,'ms_per_question':1000*elapsed/len(db),'ms_per_start_page':1000*elapsed/pg,'classify_seconds':sum(dur)},'source_link':ratio(sum(bool(q['uid'])for q in db),len(db)),'key_agreement':ratio(sum(o['key']==o['answer_source'] for o in output if o['answer_source']),sum(bool(o['answer_source'])for o in output))}
    save(DIR/'metrics.json',stats)
    print(json.dumps(stats['subjects']['ALL'],ensure_ascii=False))
def compare(path):
    before=read(path)
    after=read(DIR/'metrics.json')
    for key in ['split','gold']:
        if before[key]!=after[key]:raise ValueError('Different benchmark '+key)
    save(DIR/'comparison.json',{k:[before[k],after[k]] for k in ('metrics','subjects','timing','bench','key_agreement','source_link')})
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--compare',type=Path)
    args=parser.parse_args()
    if args.compare and args.compare.resolve()==(DIR/'metrics.json').resolve():parser.error('copy baseline before running')
    run()
    if args.compare:compare(args.compare)


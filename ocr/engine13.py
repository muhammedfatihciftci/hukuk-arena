"""Offline postprocessor for private Engine 12 review bundles. Never publishes."""
import json, re, hashlib, sys, os, unicodedata, argparse, datetime
from pathlib import Path
from collections import Counter, defaultdict
from functools import lru_cache
from PIL import Image, ImageOps, ImageFilter
from difflib import SequenceMatcher
from statistics import median
from copy import deepcopy

ROOT=Path(__file__).resolve().parent
FIELDS=['stem',*'ABCDE']
def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,data):
    p=Path(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    tmp.replace(p)
def norm(s):
    return ' '.join(unicodedata.normalize('NFC',s).translate(str.maketrans('’‘“”–—',"""''""--""")).split())
def lower(s):
    return norm(s).translate(str.maketrans('İI','iı')).lower()
def digest(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def location(k,p):
    return Path('result12')/k/'sayfalar'/f'{p}.png'
@lru_cache(12)
def canvas(k,p):
    cache=Path('scan9') if k=='anayasa' else Path('batch2')/k
    f=list(cache.glob(f'*/{p}.json'))
    if len(f)!=1:raise ValueError('uncertain page cache')
    m=load(f[0])['meta']
    im=Image.open(location(k,p)).convert('L')
    l,t,r,b=m['crop']
    factor=.987 if l/r<.03 else (.92 if p%2 else .955)
    scale=im.width*factor/r
    if m.get('angle'):
        im=im.rotate(m['angle'],Image.Resampling.BICUBIC,center=((l+r)*scale/2,(t+b)*scale/2),fillcolor=255)
    return im,scale,l,t,m
def line_crop(im,box,limits=None):
    # Extend through the last ink run, up to a whitespace gutter or column wall.
    x,y,r,b=map(round,box)
    lo,hi=limits or (0,im.width)
    if not (lo<=x<r<=hi and 0<=y<b<=im.height):raise ValueError('bad region')
    h=b-y
    stop=min(hi,r+max(32,3*h))
    a=max(lo,x-5)
    strip=im.crop((a,y,stop,b))
    gap=0
    end=r
    for i in range(r,stop):
        col=strip.crop((i-a,0,i-a+1,h))
        ink=sum(1 for z in col.tobytes() if z<160)
        if ink>=.94*h:break
        gap=gap+1 if not ink else 0
        if gap>max(9,h*.7):break
        if ink:end=i+1
    return im.crop((a,max(0,y-3),min(hi,end+4),min(im.height,b+3)))
def region(k,p,box):
    im,s,l,t,m=canvas(k,p)
    a,b,c,d=box
    x,y,r,z=[round(v*s) for v in (l+a,t+b,l+c,t+d)]
    edges=[0]+sorted(round((l+v*(m['crop'][2]-l))*s) for v in m.get('cuts',[]) if 0<v<1)+[im.width]
    wall=next((pair for pair in zip(edges,edges[1:]) if pair[0]<=x<r<=pair[1]),None)
    if not wall:raise ValueError('column overlap')
    return line_crop(im,(x,y,r,z),wall)


def join_lines(lines,words):
    out=''
    for line in lines:
        s=norm(line)
        m=re.search(r'([^\W\d_]+)-$',out)
        n=re.match(r'([^\W\d_]+)',s)
        if m and n and n[1].islower() and lower(m[1]+n[1]) in words:
            out=out[:-1]+s
        else:out=norm(out+' '+s)
    return out

TERMS=set('mahkeme mahkemece mahkemesi mahkemesinin mevzuat hukuk hukuku işveren işverenin işçinin işçi iş sözleşmesi sözleşme sözleşmenin hakları anonim şirket şirketin şirketi şirketle ortaklık ortakları ticaret ticari sermaye geçerliliğini sigorta borç borcu yönetim temsilci kambiyo çek süre ücret ödeme sözleşmeler kanunu vatandaşlığı vatandaşlık kararnamesi tarafından kurulabilir denetiminde inceleme iddiasıyla yayımlanmasından saptanması durumunda onaylanır aşağıdakilerden iflas mülkiyet oy seçim kanun anayasa ilgili kurul karar hakkı yetkisi kararından hangisi ile bir iki tam boşluğu durumu vergi ödevi işyeri izin dinlenme süreleri'.split())
def lexicon(records):
    # Never learn a spelling from a single disputed field.
    seen=Counter()
    for x in records:
        if 'row' in x and not x['audit']['issues']:
            seen.update(set(re.findall(r'[^\W\d_]+',lower(' '.join([x['row']['stem'],*x['row']['choices']])))))
    return TERMS|{s for s,n in seen.items() if n>=3}
def joins(s,words):
    suspects=[]
    for word in re.findall(r'[^\W\d_]{6,}',lower(s)):
        if word in words:continue
        pairs=[(word[:i],word[i:]) for i in range(2,len(word)-1) if word[:i] in words and word[i:] in words and (len(word[i:])>=4 or word[i:] in {'ile','bir','iki','iş'}) and word[i:] not in {'ndan','nden','ları','leri','nın','nin','nün','nun'}]
        if len(pairs)==1:suspects.append(' '.join(pairs[0]))
    return suspects
MARK=re.compile(r'(?<!\w)([ABCDE])\s*\)')
def isolate(s,f,n):
    if f=='stem':
        return re.sub(r'^\s*'+str(n)+r'[.)]\s*','',s)
    hits=list(MARK.finditer(s))
    if not hits:return s
    letters=''.join(m[1] for m in hits)
    if letters not in 'ABCDE' or f not in letters:return ''
    i=letters.index(f)
    return s[hits[i].end():hits[i+1].start() if i+1<len(hits) else None].strip()
def option_boxes(words,label):
    marks=[(i,w[5].strip()[0]) for i,w in enumerate(words) if MARK.fullmatch(w[5].strip())]
    if not marks or ''.join(t for _,t in marks) not in 'ABCDE':return None
    for j,(i,t) in enumerate(marks):
        if t!=label:continue
        run=words[i:marks[j+1][0] if j+1<len(marks) else None]
        return [min(w[0] for w in run),min(w[1] for w in run),max(w[0]+w[2] for w in run),max(w[1]+w[3] for w in run)]
def option_line(k,p,box,f):
    if f=='stem':return region(k,p,box)
    im,s,l,t,m=canvas(k,p)
    x,y,r,b=box
    ws=sorted([w for w in m['boxes'] if y<=w[1]+w[3]/2<=b],key=lambda w:w[0])
    part=option_boxes(ws,f)
    if part and x-30<=part[0]<=r:
        # Cut to the next option, never append the next answer.
        next_x=min([w[0] for w in ws if w[0]>=part[2] and MARK.fullmatch(w[5].strip())]+[im.width/s-l])
        cropped=region(k,p,part)
        return cropped.crop((0,0,min(cropped.width,round((next_x-part[0])*s)+4),cropped.height))
    return region(k,p,box)


def boxes_for(k,x):
    name=f"{k}-{x['page']}-{x['number']}.json"
    saved={}
    for folder in ['retries12','fields12']:
        p=Path(folder)/name
        if p.exists():
            a=load(p)
            for v in a if isinstance(a,list) else [a]:
                if v.get('boxes'):saved.setdefault(v['field'],v['boxes'])
    return saved
def reread(api,k,x,f,boxes,words):
    parts=[]
    for p,b in boxes:
        if not x['page']<=p<=x['last']:raise ValueError('foreign page')
        parts.append(option_line(k,p,b,f))
    result=[]
    for scale in (2,3):
        ts=[]; conf=[]
        for im in parts:
            im=ImageOps.autocontrast(im).resize((im.width*scale,im.height*scale),Image.Resampling.LANCZOS)
            if scale==3:im=im.filter(ImageFilter.UnsharpMask(radius=1,percent=120))
            s,c=api(im)
            ts.append(s);conf.append(c)
        result.append([isolate(join_lines(ts,words),f,x['number']),round(min(conf),3)])
    return result
def label_values(row):
    return dict(zip(FIELDS,[row['stem'],*row['choices']]))
def scan(keys):
    # Only local cached PNGs and the installed Turkish model, no PDF plug-ins or network.
    from engines12 import BelgeX
    api=BelgeX()
    try:
        for k in keys:
            if k not in LAW_SCOPE or hashlib.sha256(Path(k+'.pdf').read_bytes()).hexdigest()!=load(ROOT/'books.json')[k]['sha']:raise ValueError('Edition mismatch')
            rows=load(Path('result12')/k/'review.json')
            words=lexicon(rows)
            for x in rows:
                if 'row' not in x:continue
                areas=boxes_for(k,x)
                fields=set(x['audit'].get('uncertain',[]))
                if set(x['audit']['issues'])&{'critical_check','number_check','text','choices'}:fields.update(areas)
                if not fields:continue
                f=cache_path(k,x)
                if f.exists() and load(f)['hash']==digest(x):continue
                data={}
                for lab in sorted(fields):
                    if lab not in areas:continue
                    try:data[lab]=reread(api,k,x,lab,areas[lab],words)
                    except (ValueError,FileNotFoundError,StopIteration):data[lab]=[]
                save(f,dict(hash=digest(x),reads=data))
    finally:api.close()
def cache_path(k,x):
    return Path('result13')/k/'fields'/f"{x['page']}-{x['number']}.json"


def clean_title(s):
    return re.sub(r'(?i)\bor(?:ijinal|jinal|ijinai)\s+soru\b','Orijinal Soru',norm(s))
def title_check(row,heads):
    votes=defaultdict(set)
    for tag,h in heads.items():
        if not h:continue
        yr,title=h
        if type(yr)!=int or not 1900<=yr<=datetime.date.today().year:continue
        t=clean_title(title)
        if not re.search(r'(?i)kpss|smmm|hak[iİıî]mlik|sayıştay|gys|yargı|kaymakam|sınav|denklik|hmgs|avukat',t):continue
        if re.search(r'[|?!<>]|\s[a-zA-Z][.,]?$|güncelle|uyarla',t,re.I):continue
        votes[yr,t].add(tag)
    years={h[0] for h in heads.values() if h}
    if row.get('exam_year'):years.add(row['exam_year'])
    if len(years)>1:return None,'year_conflict'
    candidates=[k for k,v in votes.items() if len(v)>=2]
    if len(candidates)!=1:return None,'header_check'
    y,t=candidates[0]
    old=row.get('exam_name') or ''
    if old and re.findall(r'\d{4}',old)!=re.findall(r'\d{4}',t):return None,'header_years'
    if old and SequenceMatcher(None,lower(old),lower(t)).ratio()<.78:return None,'header_check'
    return (y,t),None

def readings(k,rows):
    from verify11 import parts
    base=Path('scan9') if k=='anayasa' else Path('batch2')/k
    alt=Path('layer12')/(k+'.json')
    ref=load(alt) if alt.exists() else {}
    if not ref:
        f=Path('texts.json' if k=='anayasa' else 'batch2/'+k+'.json')
        if f.exists():ref=load(f)
    if isinstance(ref,list):ref={str(i):s for i,s in enumerate(ref,1)}
    @lru_cache(12)
    def page(p):
        src=list(base.glob(f'*/{p}.json'))
        file=Path('verify11')/k/f'{p}.json'
        return {'scan':load(src[0])['text'] if len(src)==1 else '',
                'layer':ref.get(str(p),''),
                'crop':'\n\f\n'.join(v['text'] for v in load(file)) if file.exists() else ''}
    for i,x in enumerate(rows):
        if 'row' not in x:continue
        n=x['number'];p=x['page']
        nxt=rows[i+1]['number'] if i+1<len(rows) else n+1
        group={}
        for tag in ['scan','layer','crop']:
            s='\n'.join(page(j)[tag] for j in range(p,min(x['last'],p+6)+1))
            v=parts(s,n,nxt)
            if v:
                from verify11 import Q,SOL,ANS
                anchors=[m.end() for m in Q.finditer(s) if int(m[1])==n]
                if len(anchors)==1 and len(v['key'])==1:
                    tail=s[anchors[0]:]
                    sol=SOL.search(tail)
                    end=ANS.search(tail,sol.end()) if sol else None
                    if end:v['solution']=norm(tail[sol.end():end.start()])[:2200]
                group[tag]=v
        heads={tag:v['head'] for tag,v in group.items()}
        hf=Path('headers11')/k/f'{p}.json'
        h=load(hf).get(str(n)) if hf.exists() else None
        if h and h.get('confidence',0)>=80:heads['line']=(h['year'],h['title'])
        yield x,group,heads


def critical(s):
    return re.findall(r'%?\d+(?:[.,/:]\d+)*%?|\b[iıvx]+\b|\b(?:en (?:az|çok|fazla)|\w*(?:doğru|yanlış|değil|olamaz|olabilir|mez|maz|süre)\w*|(?:saat|gün|hafta|yıl|ay|dakika|madde)\w*)\b',lower(s))
def flags(s):
    return bool(re.search(r'�|[|<>]|\s[,.]$|[?]\s*\S|[a-zçşğüıö][A-ZÇŞĞÜİÖ][a-zçşğüıö]|(?i:çözüm\s*:|cevap\s*[A-E]\b)',s))
def compare(old,values,regional,words):
    # Count alternate scalings of the same image as one source.
    votes=defaultdict(set)
    for tag,v in values.items():
        if v:votes[norm(v)].add(tag)
    extra=[norm(v) for v,c in regional if v and c>=.85]
    if len(extra)>=2 and len(set(extra))==1:votes[extra[0]].add('region')
    good=[s for s,tags in votes.items() if len(tags)>=2]
    target=norm(old)
    alerts=set()
    if len(good)!=1 or target not in good:alerts.add('field_check')
    if any(critical(v)!=critical(old) for v in list(votes)+extra):alerts.add('critical_check')
    if flags(old) or joins(old,words):alerts.add('text')
    hint=good[0] if len(good)==1 and good[0]!=target else None
    if hint and (critical(hint)!=critical(old) or flags(hint)):hint=None
    return alerts,hint,sorted(votes.get(target,[]))
def audit_fields(x,group,heads,regional,words):
    row=deepcopy(x['row']);row['active']=False
    if x.get('table'):row['explanation']=''
    old=set(x['audit']['issues'])
    problems=old-{'field_check','exam','header_check'}
    title,issue=title_check(row,heads)
    if issue:
        if 'exam' in old or 'header_check' in old or issue!='header_check' or not row.get('exam_year') or not row.get('exam_name'):problems.add(issue)
    elif title!=(row.get('exam_year'),row.get('exam_name')):
        row.update(exam_year=title[0],exam_name=title[1])
    evidence={};suggest={}
    for f,s in label_values(row).items():
        values={tag:v['fields'].get(f,'') for tag,v in group.items()}
        alerts,hint,tags=compare(s,values,regional.get(f,[]),words)
        if len(set(x['audit']['evidence'].get(f,[])))>=2 and f not in x['audit'].get('uncertain',[]) and not hint:
            alerts.discard('field_check')
        if hint:suggest[f]=hint
        problems.update(alerts)
        evidence[f]=dict(alerts=sorted(alerts),sources=tags)
    # Drop stale numeric/negation warnings only if every old pass is accounted for.
    if (group and set(x['audit'].get('sources',{}))==set(group)
        and all(v['order']=='ABCDE' and set(v['fields'])==set(FIELDS) for v in group.values())
        and all(not e['alerts'] and len(e['sources'])>=2 for e in evidence.values())
        and not x['audit'].get('retries') and not x['audit'].get('vision')
        and not any('field12' in v for v in x['audit']['evidence'].values())):
        problems-= {'critical_check','number_check'}
    if not title and not any(h and h[0]==row.get('exam_year') and lower(clean_title(h[1]))==lower(clean_title(row.get('exam_name') or '')) for h in heads.values()):problems.add('header_check')
    if any(v.get('invalid') for v in group.values()):problems.add('invalid')
    return row,problems,evidence,suggest

def archived(k,x):
    # Recorded reads can be replayed without opening PDFs or invoking a recognizer.
    path=Path('retries12')/f"{k}-{x['page']}-{x['number']}.json"
    out=defaultdict(list)
    if path.exists():
        for v in load(path):
            if v.get('field') in FIELDS and v.get('value'):
                out[v['field']].append([v['value'],v.get('confidence',0)])
    return out
def image_check(k,x,row,proofs,problems,evidence):
    pending=set()
    for f,s in label_values(row).items():
        entry=proofs.get(f)
        if not entry:continue
        pg=location(k,x['page'])
        if not pg.exists() or entry.get('image')!=hashlib.sha256(pg.read_bytes()).hexdigest() or entry.get('before')!=s:
            problems.add('image_mismatch');continue
        t=entry['after']
        if not t.strip() or critical(t)!=critical(s) or flags(t):
            problems.add('image_conflict');continue
        if f=='stem':row['stem']=t
        else:row['choices'][FIELDS.index(f)-1]=t
        evidence[f]['visual']=entry['image']
        pending.add(f)
    header=proofs.get('exam')
    if header and header['before']==row.get('exam_name') and header['year']==row.get('exam_year'):
        pg=location(k,x['page'])
        if pg.exists() and hashlib.sha256(pg.read_bytes()).hexdigest()==header['image']:
            row['exam_name']=header['after']
            problems.discard('header_check')
            problems.discard('exam')
    if pending and all(f in pending or 'field_check' not in v['alerts'] for f,v in evidence.items()):
        problems.discard('field_check')
    if pending and 'text' not in x['audit']['issues'] and all(f in pending or 'text' not in v['alerts'] for f,v in evidence.items()):
        problems.discard('text')
    return pending


LAW_SCOPE={'anayasa':[2709,2820,2839,298,6216],'ticaret':[6102,6098,1163,5941,6769],'is':[4857,6356,6331,1475,5510,6098,5953,854],'milletlerarasi':[5718,5901,6458,6735,5682]}
def references(k,s):
    result=[]
    for m in re.finditer(r'(?i)(?<!\w)(?:madde(?:si)?\s*|m(?:d)?\.\s*)(\d{1,4})\b',s):
        laws=re.findall(r'\b(\d{3,4})\s+sayılı',s[max(0,m.start()-120):m.start()])
        number=int(laws[-1]) if laws else LAW_SCOPE[k][0]
        if number in LAW_SCOPE[k]:result.append([number,int(m[1])])
    return result
def legal_hash(row):
    return digest({k:row.get(k) for k in ('stem','choices','correct','category','source','source_page','exam_name','exam_year','question_type')})
def law_check(row,record,current,today=None):
    # Trusted private review decisions are separate from search results and OCR hints.
    today=today or datetime.date.today()
    if not record:return 'law_review'
    if record.get('hash')!=legal_hash(row):return 'changed'
    if record.get('answer')!=row['correct'] or record.get('unique') is not True or not record.get('reason'):return 'ambiguous'
    if record.get('original') is not True or record.get('at_exam')!=row['exam_year']:return 'exam_version'
    try:
        checked=datetime.date.fromisoformat(record['date'])
        if not 0<=(today-checked).days<90:return 'stale'
        if not record['articles']:return 'no_article'
        for a in record['articles']:
            law,art=a['law'],a['article']
            snapshot=current[f'{law}:{art}']
            if snapshot['url']!=f'https://www.mevzuat.gov.tr/MevzuatMetin/1.5.{law}.pdf':return 'source'
            if not 0<=(today-datetime.date.fromisoformat(snapshot['date'])).days<90:return 'stale'
            if not snapshot['text'].strip() or digest(norm(snapshot['text']))!=a['digest']:return 'law_changed'
            if not re.search(r'(?i)\bmadde\s+'+re.escape(str(art))+r'\b',snapshot['text']):return 'wrong_article'
    except (ValueError,TypeError,KeyError):return 'missing_law'
    return None


def game(row,group):
    issues=set()
    c=row.get('correct')
    if type(c)!=int or not 0<=c<5:return {'answer'}
    answer='ABCDE'[c]
    keys=[v['key'] for v in group.values() if v.get('key')]
    if len(keys)<2 or not all(k==[answer] for k in keys):issues.add('key_check')
    if not any(v.get('order')=='ABCDE' for v in group.values()) or any(len(v.get('order',''))==5 and v['order']!='ABCDE' for v in group.values()):issues.add('order')
    if re.search(r'[,.;]{2,}|[|©<>]|[a-z]SMMM|\s[a-zçğıöşü]{1,2}[,.]?$',row.get('exam_name') or ''):issues.add('header_check')
    if row.get('question_type')!='exam' or row.get('category')=='Milletlerarası Kamu Hukuku':issues.add('excluded')
    if not row.get('source_page') or not row.get('exam_name') or not row.get('exam_year'):issues.add('source')
    if re.search('uyarla|uyaria|güncellen|güncelleme|güncel mevzuat|değişen mevzuat|özgün soru|deneme sorusu',lower(str(row.get('exam_name'))+' '+row['stem'])):issues.add('adapted')
    if len(row['choices'])!=5 or len(set(map(lower,row['choices'])))!=5:issues.add('choices')
    if '?' not in row['stem'] or len(row['stem'])<12:issues.add('stem')
    if any(not norm(v) or flags(v) for v in [row['stem'],*row['choices']]):issues.add('text')
    return issues
def replay():
    old=load('check835.json');diff=load('diff13.json')
    if len(old)!=len(diff):raise ValueError('different archive lengths')
    data={}
    for a,b in zip(old,diff):
        if any(a[f]!=b[f] for f in ('k','p','n','stem','choices','ans')):raise ValueError('different archive')
        fields=dict(b['sources'])
        group={tag:dict(head=h,key=keys,order=o,invalid=bad,fields=fields[tag],solution=s) for tag,h,keys,o,matched,bad,s in a['sources']}
        data[a['k'],a['p'],a['n']]=(a,group)
    return data
def replay_rows(k,rows,data):
    for x in rows:
        if 'row' not in x:continue
        p=x['page'];n=x['number']
        a,g=data[k,p,n]
        if x['row']['stem']!=a['stem'] or x['row']['choices']!=a['choices'] or x['answer']!=a['ans']:raise ValueError('row changed')
        heads={tag:v['head'] for tag,v in g.items()}
        h=Path('headers11')/k/f'{p}.json'
        saved=load(h).get(str(n)) if h.exists() else None
        if saved and saved['confidence']>=80:heads['line']=(saved['year'],saved['title'])
        yield x,g,heads
def run(keys,visual=None,reviews=None,laws=None,archive=False):
    visual=visual or {};reviews=reviews or {};laws=laws or {}
    data=replay() if archive else None
    allrows=[];counts=Counter();duplicates=defaultdict(list)
    for k in keys:
        if k not in LAW_SCOPE:raise ValueError('unknown edition')
        source_file=Path(k+'.pdf')
        if source_file.exists() and hashlib.sha256(source_file.read_bytes()).hexdigest()!=load(ROOT/'books.json')[k]['sha']:
            raise ValueError('Edition mismatch')
        rows=load(Path('result12')/k/'review.json')
        words=lexicon(rows)
        counts['incomplete']+=sum('row' not in x for x in rows)
        for x,g,h in replay_rows(k,rows,data) if archive else readings(k,rows):
            ident=f"{k}-{x['page']}-{x['number']}"
            path=cache_path(k,x)
            local=load(path) if path.exists() else {}
            reg=archived(k,x)
            if local.get('hash')==digest(x):
                for f,pair in local['reads'].items():
                    if pair:reg[f].extend(pair)
            row,issues,ev,hints=audit_fields(x,g,h,reg,words)
            visual_fields=image_check(k,x,row,visual.get(ident,{}),issues,ev)
            issues.update(game(row,g))
            if x.get('answer') not in (None,'') and type(row.get('correct'))==int and row['correct'] in range(5) and 'ABCDE'[row['correct']]!=x['answer']:issues.add('answer')
            if not x.get('answer'):issues.add('answer')
            source=next((v.get('solution','') for v in g.values() if v.get('solution')),'')
            legal=law_check(row,reviews.get(ident),laws)
            if legal:issues.add(legal)
            if x.get('table'):row['explanation']=''
            if row['active'] or (x.get('table') and row['explanation']):raise ValueError('unsafe output')
            sig=(lower(row['stem']),tuple(sorted(map(lower,row['choices']))))
            obj=dict(id=ident,row=row,issues=issues,fields=ev,visual=sorted(visual_fields),suggestions=hints,refs=references(k,source),hash=legal_hash(row),prior=x['audit']['issues'],regional=sorted(reg))
            duplicates[sig].append(obj);allrows.append(obj)
    if len(set(a['id'] for a in allrows))!=len(allrows):raise ValueError('duplicate identifier')
    for records in duplicates.values():
        if len(records)>1:
            for obj in records:obj['issues'].add('duplicate')
    for obj in allrows:
        obj['issues']=sorted(obj['issues'])
        obj['stage']='review' if obj['issues'] else 'candidate'
        counts[obj['stage']]+=1
        counts['image_fields']+=len(obj['visual'])
        counts['regional_fields']+=len(obj['regional'])
    for k in keys:
        records=[a for a in allrows if a['id'].startswith(k+'-')]
        out=Path('result13')/k
        board(k,records)
        save(out/'review.json',records)
        save(out/'candidates.json',[a['row'] for a in records if not a['issues']])
        save(out/'incomplete.json',[x for x in load(Path('result12')/k/'review.json') if 'row' not in x])
    save('result13/summary.json',counts)
    return counts

def board(k,records):
    path=Path('result12')/k
    out=Path('result13')/k
    items=load(path/'review.json')
    indexed={a['id']:a for a in records}
    for x in items:
        if 'row' not in x:continue
        a=indexed[f"{k}-{x['page']}-{x['number']}"]
        x['row']=a['row']
        x['audit'].update(status=a['stage'],issues=a['issues'],score=100 if not a['issues'] else min(99,x['audit'].get('score',0)))
        x['retry']=x.get('retry',[])+[f'{f} · {s}' for f,s in a['suggestions'].items()]
        if x.get('table'):x.pop('solution_preview',None)
    cat=next(x['row']['category'] for x in items if 'row' in x)
    data=dict(category=cat,source=k+'.pdf',hash=digest(items),items=items)
    save(out/'summary.json',dict(book=k,total=len(items),status=Counter(x['audit']['status'] for x in items),version=13))
    (out/'records.js').write_text('const pack='+json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')+';',encoding='utf8')
    template=(ROOT/'review12.html').read_text(encoding='utf-8-sig')
    (out/'index.html').write_text(template.replace('KITAPADI',cat).replace('12.0','13.0'),encoding='utf8')

def finish(keys):
    private=[Path(name+'13.json') for name in ('visual','reviews','laws')]
    return run(keys,*(load(p) if p.exists() else {} for p in private))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('books',nargs='+',choices=LAW_SCOPE)
    p.add_argument('--scan',action='store_true')
    p.add_argument('--archive',action='store_true')
    for key in ('visual','reviews','laws'):p.add_argument('--'+key,type=load)
    args=p.parse_args()
    if args.scan:scan(args.books)
    print(run(args.books,args.visual,args.reviews,args.laws,args.archive))


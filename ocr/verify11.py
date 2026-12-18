"""Hukuk Arena 11.0. Offline verification of passive records; never publish."""
import json,re,unicodedata,sys,hashlib,itertools,difflib
from collections import Counter,defaultdict
from pathlib import Path
from quality import ANS,EXAM,BONUS,INVALID,SOL
from reconcile10 import LEX
from read11 import get,ROOT
BOOKS=('anayasa','is','ticaret','milletlerarasi')
LABELS=['stem','A','B','C','D','E']
M=re.compile(r'(?<!\w)([ABCDE]|©|CO|GC|Cc|O|0)\s*\)')
Q=re.compile(r'(?m)^[ \t|]*(\d{1,3})[.)][ \t]*')
H=re.compile(r'(?m)^[ |!©(–—-]*((?:19|20)\d{2})[ \t–—-]*(.*)')
EXTRA=re.compile(r'İçişleri|İhale Kurumu|Milli Emlak|SMMM|GYS|STS|Denklik|Yeterlik|Teftiş|Bankası|Gelir İdaresi',re.I)
NOISE=re.compile(r'[�|¦©<>_*~{}\\]|[a-zçğıöşü][A-ZĞİÖŞÜ][a-zçğıöşü]|(?<!\w)(?:Ni|ooo|iii|ii|o)(?!\w)|\d{3,}sayılı|[a-zçğıöşü]{3}\d{2,}',0)
SPACE=re.compile(r'(?i)aşağıdaki(?:lerd[eai]n(?:hangisi|biri)|ifade|durum|kişi|hangi)|hangisi(?:doğru|yanlış|aşağı|değil)|kanunu(?:na|nda|nun)göre|sayılı(?:kanun|türk|iş)|göre(?:aşağıdaki|hangisi)|işçilerin(?:doğum|çalış)|[a-zçğıöşü]{29,}')
ROM=re.compile(r'(?<!\w)(VIII|VII|VI|IV|V|III|II|I)[.)(\-–—]\s*')
TERMS={w.lower() for w in LEX}|{'hakimler','hakimleri','hâkimler','yönetici','yöneticiler','yönetime','anayasayı','meclise','hâkim','hakim'}
def flat(s):
 s=unicodedata.normalize('NFC',s.replace('\r','').replace('\x02','').replace('\xad',''))
 s=re.sub(r'(?<=\w)-[ \t]*\n\s*(?=[a-zçğıöşü])','',s)
 return ' '.join(s.split())
def canon(s):
 # Spaces BETWEEN words, decimals, Turkish characters, numbers and negation survive.
 s=flat(s).translate(str.maketrans('‘’“”–—','\'\'""--'))
 s=re.sub(r'\s*([,;:?!()\'"]) *',r'\1',s)
 return re.sub(r' *- *','-',s)
def header(s):
 s=flat(s).strip(' |—–-©')
 s=re.sub(r'^[| .–—-]+|[ |—–-]+$','',s)
 if len(s)>185 or not (EXAM.search(s) or EXTRA.search(s)):return ''
 if NOISE.search(s) or re.search(r"[?!=]|[a-zçöğü]{2}\.[ ]+[A-Z]|[A-Za-zÇŞİĞÜÖçşığüö]{27,}|['’]{2}|[a-zçğıöşü]{2}\d{4}",s):return ''
 if s.count('(')!=s.count(')'):return ''
 return s
def heading(before):
 # Only the last contiguous header immediately above this exact number.
 ls=[s.strip() for s in before.splitlines() if s.strip()][-4:]
 for i in range(len(ls)-1,-1,-1):
    m=H.match(ls[i])
    if m:
        t=header(' '.join([m[2],*ls[i+1:]]))
        return (int(m[1]),t) if t and 1900<=int(m[1])<=2026 else None
    if '?' in ls[i] or ANS.search(ls[i]) or SOL.search(ls[i]) or Q.match(ls[i]):break
def parts(text,num,nextnum):
 """Reject ambiguous anchors. Do not search other pages for an answer alone."""
 text=text.replace('\r','').replace('\x02','')
 hits=[]
 for match in Q.finditer(text):
    if int(match[1])!=num:continue
    tail=text[match.end():]
    # Stop at a new exam heading or the next numbered question.
    stops=[len(tail)]
    for h in H.finditer(tail):
        if EXAM.search(h[2]) or EXTRA.search(h[2]):stops.append(h.start());break
    for q in Q.finditer(tail):
        if int(q[1])==nextnum and ('?' in tail[q.end():q.end()+900] or M.search(tail[q.end():q.end()+450])):
            stops.append(q.start());break
    tail=tail[:min(stops)]
    bonus=BONUS.search(tail)
    if bonus:tail=tail[:bonus.start()]
    sol=SOL.search(tail)
    answers=list(ANS.finditer(tail))
    end=sol.start() if sol else (answers[0].start() if answers else len(tail))
    ep=tail.find('\f')
    if ep>=0 and 'E)' in tail[:ep]:end=min(end,ep)
    body=tail[:end];opts=list(M.finditer(body))
    # A lone glyph is usable only as a boundary, never evidence of complete order.
    weak=False
    if ''.join(o[1] for o in opts)=='ABDE':
        half=body[opts[1].end():opts[2].start()]
        ms=list(re.finditer(r'(?<!\S)(?:[©OG]|GO\))(?=\s)',half))
        if len(ms)==1:
            start=opts[1].end()+ms[0].start()
            body=body[:start]+'C)'+body[start+len(ms[0][0]):]
            opts=list(M.finditer(body));weak=True
    if '?' not in body and len(opts)<2:continue
    values={};letters=''.join(m[1] if m[1] in 'ABCDE' else 'C' for m in opts)
    if opts and opts[0][1]=='A':values['stem']=flat(re.sub(r'^[—–-]\s+','',body[:opts[0].start()]))
    for j,m in enumerate(opts):
        letter=letters[j]
        if letters.count(letter)!=1:continue
        if j+1<len(opts) and ord(letters[j+1])==ord(letter)+1:
            values[letter]=flat(body[m.end():opts[j+1].start()])
        elif letter=='E' and j==len(opts)-1 and (sol or answers or end==ep):
            values[letter]=flat(re.sub(r'\n[ o.><|–—-]+$', '',body[m.end():].rstrip()))
    keys=[m[1].upper() for m in answers if m.start()>=end and m.start()>(opts[-1].end() if opts else 0)]
    hits.append(dict(fields=values,order=letters if not weak else "AB?DE",key=keys,head=heading(text[:match.start()]),invalid=bool(INVALID.search(tail)),markers=[m[1] for m in opts]))
 return hits[0] if len(hits)==1 else None
def guard(row):
 why=set()
 if re.search(r'(?i)orijinai|orijinalsoru|orjinal|[!?*<>]|[a-zçğıöşü]{3}için\b',row.get('exam_name') or ''):why.add('exam')
 if not row.get('stem') or '?' not in row['stem']:why.add('stem')
 if len(row['choices'])!=5 or len(set(map(canon,row['choices'])))!=5 or not all(s.strip() for s in row['choices']):why.add('choices')
 if type(row.get('correct'))!=int or not 0<=row['correct']<=4:why.add('answer')
 body=' '.join([row['stem'],*row['choices']])
 if re.search(r'(?i)\b(?:il|ıı|ıi|iı)[.)-]\s|[a-zçğıöşü]ileilgili|[a-zçğıöşü]işveren|[a-zçğıöşü]hakkında|[a-zçğıöşü]tarafından|işçinin[a-zçğıöşü]|[a-zçğıöşü]olarak\b',body):why.add('text')
 if NOISE.search(body) or SPACE.search(body) or re.search(r'(?i)çözüm\s*:|cevap\s+[A-E]\b|\b(?:müessir|orijinal soru)\b',body):why.add('text')
 if re.search('(?i)olay[ıa] göre|yukarıdaki olay|verilen bilgilere göre|bu olayda',row['stem']) and len(row['stem'])<200:why.add('shared_context')
 marks=ROM.findall(row['stem'])
 if marks or re.search(r'(?i)\b(?:yalnız|öncül)\b',body) and re.search(r'\b[IV]+\b',body):
    if len(marks)<2 or marks!=['I','II','III','IV','V','VI','VII','VIII'][:len(marks)]:why.add('roman')
    used=set(re.findall(r'\b[IV]+\b',' '.join(row['choices'])))
    if used-set(marks) or re.search(r'(?<!\w)[İil1|][İiIl1|]*(?!\w)',' '.join(row['choices'])):why.add('roman')
 if not isinstance(row.get('exam_year'),int) or not 1900<=row['exam_year']<=2026 or not header(row.get('exam_name') or ''):why.add('exam')
 if not row.get('source_page') or not row.get('topic') or not row.get('category'):why.add('source')
 return why
def audit(x,reads):
 row=x.get('row');flags=set(x.get('flags',[]))
 if not row:return dict(status='incomplete',issues=x['errors'] or ['missing'],score=0,evidence={},changed=[])
 why=set(x['errors']);changed=[]
 if x.get('table'):row['explanation']=''
 row['active']=False
 if flags & {'year_conflict','duplicate_number','key_conflict','shared_context'}:why.update(flags & {'year_conflict','duplicate_number','key_conflict','shared_context'})
 if any(t.lower() not in TERMS for t in x.get('terms',[])):why.add('legal_spelling')
 heads=[v['head'] for v in reads.values() if v['head']]
 years={t[0] for t in heads}
 if row['exam_year']:years.add(row['exam_year'])
 if len(years)>1:why.add('year_conflict')
 agree=Counter((y,canon(s)) for y,s in heads)
 if len(years)==1 and agree and agree.most_common(1)[0][1]>=2 and (not row['exam_year'] or not header(row['exam_name'] or '')):
    year,txt=agree.most_common(1)[0][0]
    row.update(exam_year=year,exam_name=next(s for y,s in heads if canon(s)==txt))
    changed.append('exam')
 evidence={}
 evidence['exam']=[k for k,v in reads.items() if v['head'] and v['head'][0]==row['exam_year'] and canon(v['head'][1])==canon(header(row['exam_name'] or ''))]
 if not evidence['exam']:why.add('header_check')
 if any(v['invalid'] for v in reads.values()):why.add('invalid')
 if any(len(v['key'])>1 for v in reads.values()):why.add('multiple_solutions')
 keys=set(itertools.chain.from_iterable(v['key'] for v in reads.values()))
 if x.get('answer'):keys.add(x['answer'])
 if len(keys)>1:why.add('key_conflict')
 correct='ABCDE'[row['correct']] if type(row.get('correct'))==int and row['correct'] in range(5) else ''
 if x.get('answer')!=correct:why.add('answer')
 evidence['answer']=[k for k,v in reads.items() if v['key']==[correct]]
 if len(evidence['answer'])<2:why.add('key_check')
 evidence['order']=[k for k,v in reads.items() if v['order']=='ABCDE']
 if not evidence['order']:why.add('choices')
 if any(sorted(v['order'])==list('ABCDE') and v['order']!='ABCDE' for v in reads.values()):why.add('choices')
 for i,label in enumerate(LABELS):
    s=row['stem'] if i==0 else (row['choices'][i-1] if len(row['choices'])>=i else '')
    options={k:v['fields'][label] for k,v in reads.items() if label in v['fields']}
    votes=Counter(canon(t) for t in options.values())
    if votes:
        val,n=votes.most_common(1)[0]
        if n>=2 and val!=canon(s) and re.sub(' ','',val)==re.sub(' ','',canon(s)) and not re.search(r'\d|[IV]{2}',s):
            better=next(t for t in options.values() if canon(t)==val)
            if len(better.split())>len(s.split()) and (NOISE.search(s) or SPACE.search(s)) and not (NOISE.search(better) or SPACE.search(better)):
                if i==0:row['stem']=better
                else:row['choices'][i-1]=better
                changed.append(label);s=better
    evidence[label]=[k for k,t in options.items() if canon(t)==canon(s) and s]
    if len(evidence[label])<2:why.add('field_check')
    for t in options.values():
        if canon(t)==canon(s):continue
        if re.findall(r'\d+(?:[.,/]\d+)*|\b[IV]+\b',s)!=re.findall(r'\d+(?:[.,/]\d+)*|\b[IV]+\b',t):why.add('number_check')
        if re.findall(r'(?i)\b(?:yanlış\w*|doğru\w*|değil\w*|\w*(?:mez|maz|mamaktadır|memektedir|mamalı|memeli|sızdır|sizdir)|süre\w*|yıl\w*|hafta\w*|gün\w*|saat\w*|ay(?:lık|dır|dan|da)?)\b',s)!=re.findall(r'(?i)\b(?:yanlış\w*|doğru\w*|değil\w*|\w*(?:mez|maz|mamaktadır|memektedir|mamalı|memeli|sızdır|sizdir)|süre\w*|yıl\w*|hafta\w*|gün\w*|saat\w*|ay(?:lık|dır|dan|da)?)\b',t):why.add('critical_check')
 why.update(guard(row))
 if 'roman' in flags and not ROM.search(row['stem']) and re.search(r'\b[IVİil1]+\b',' '.join(row['choices'])):why.add('roman')
 return dict(status='review' if why else 'candidate',issues=sorted(why),changed=changed,evidence=evidence,score=round(100*sum(len(v)>=(1 if f in ('order','exam') else 2) for f,v in evidence.items())/9))

def block(a,k):
 return (a['page'],a['number'])
def run(k,partial=False):
 d=Path('out10' if k=='anayasa' else 'OcrGrup2/'+k)
 book=get(ROOT/'books.json')[k]
 if hashlib.sha256(Path(k+'.pdf').read_bytes()).hexdigest()!=book['sha']:raise ValueError('Book mismatch')
 rows=get(d/'review.json')
 first=Path('scan9' if k=='anayasa' else 'batch2/'+k)
 cached={int(p.stem):get(p)['text'] for p in first.glob('*/*.json') if p.stem.isdigit()}
 ref=dict(enumerate(get('texts.json'),1)) if k=='anayasa' else {int(n):v for n,v in get('batch2/'+k+'.json').items()}
 alt={int(p.stem):'\n'.join(r['text']+'\n\f\n' for r in get(p)) for p in (Path('verify11')/k).glob('*.json') if p.stem.isdigit()}
 pages={'scan':cached,'layer':ref,'crop':alt}
 for i,x in enumerate(rows):
    n=x['number'];p=x['page'];end=x['last'];r=x.get('row')
    x['prior']='incomplete' if not r else 'metadata' if not (r.get('exam_name') and r.get('exam_year')) else 'flagged' if x['flags'] or x['errors'] else 'clean'
    if not partial and p in cached and p not in alt:raise ValueError(('Unfinished',k,p))
    if r and r['source_page']!=p:raise ValueError('page')
    nr=rows[i+1]['number'] if i+1<len(rows) else n+1 if n else None
    reads={}
    if r and n:
        for tag,m in pages.items():
            s='\n'.join(m.get(j,'') for j in range(p,min(end,p+6)+1))
            v=parts(s,n,nr)
            if v:reads[tag]=v
    hf=Path('headers11')/k/f'{p}.json'
    if hf.exists() and r:
        extra=get(hf).get(str(n))
        if extra and extra['confidence']>=75:
            reads['line']=dict(head=(extra['year'],extra['title']),order='',key=[],fields={},invalid=False)
    x['audit']=audit(x,reads)
    a=x['audit']
    a['sources']={tag:dict(year=v['head'][0] if v['head'] else None,keys=v['key'],order=v['order']) for tag,v in reads.items()}
    if r:
        a['uncertain']=[label for label in LABELS if len(a['evidence'][label])<2]
        if r['category']=='Milletlerarası Kamu Hukuku':raise ValueError('out of scope')
        if r['category']!=('Milletlerarası Özel Hukuk' if k=='milletlerarasi' else book['category']):raise ValueError(r['category'])
        if not r.get('exam_year') or not r.get('exam_name'):a['status']='metadata'
        if not n or not p or not r.get('source') or end<p or end-p>6:
            a['issues'].append('source');a['status']='review'
 duplicates(rows)
 out=Path('result11')/k;out.mkdir(parents=True,exist_ok=True)
 candidates=[x['row'] for x in rows if x['audit']['status']=='candidate']
 counter=Counter(x['audit']['status'] for x in rows)
 stats=dict(total=len(rows),statuses=counter,prior={name:Counter(x['audit']['status'] for x in rows if x['prior']==name) for name in ['flagged','clean','metadata','incomplete']},issues=Counter(f for x in rows for f in x['audit']['issues']),changes=Counter(f for x in rows for f in x['audit']['changed']),pages=len(alt))
 for name,obj in [('review',rows),('candidates',candidates),('summary',stats)]:
    (out/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding='utf8')
 print(k,stats['pages'],counter,stats['prior']['flagged'],stats['issues'].most_common(8),stats['changes'],flush=True)
 return rows
def duplicates(rows):
 groups=defaultdict(list)
 for x in rows:
    if 'row' not in x:continue
    r=x['row']
    norm=lambda t:re.sub(r'\W','',t.casefold())
    groups[(norm(r['stem']),*sorted(map(norm,r['choices'])))].append(x)
 for group in groups.values():
    if len(group)>1:
        for x in group:
            a=x['audit'];a['issues'].append('duplicate')
            if a['status']=='candidate':a['status']='review'
if __name__=='__main__':
 for k in BOOKS:
    if k in sys.argv or not set(BOOKS).intersection(sys.argv):run(k,'--partial' in sys.argv)

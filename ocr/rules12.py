from fields12 import *
from verify11 import guard,canon,header,ROM,TERMS,ANS,INVALID,BONUS
import unicodedata, difflib
def tr(s):return unicodedata.normalize('NFC',s).translate(str.maketrans('İI','iı')).lower()
GLUED=re.compile(r'(?i)\b(?:aşağıdaki(?:ifade|durum|kişi|hüküm|seçenek)|hangisi(?:doğru|yanlış|değil)|sayılı(?:Türk|İş|Kanun)|işvereninborç|[a-zçğıöşü]+(?:ilegili|ileilgili|nagöre|tarafından|yapılması|sözleşmesi)|\d+sayılı)|[a-zçğıöşü]{28,}',re.I)
def risk(t):
    return bool(GLUED.search(t) or re.search(r'[a-zçğıöşü][A-ZÇĞİÖŞÜ][a-zçğıöşü]|[|�¦]',t))
def spacing(orig,variants):
    # Only accept a boundary if two distinct source passes contain that exact spacing.
    candidates=collections.Counter(canon(s) for s in variants.values())
    good=[s for s,n in candidates.items() if n>=2 and len(s.split())>len(orig.split()) and not risk(s)
          and canon(orig).replace(' ','')==s.replace(' ','') and not re.search(r'\d\s+\d|\b[IV]+\s+[IV]+\b',s)]
    return good[0] if risk(orig) and len(good)==1 else orig
LEGAL={tr(w) for w in TERMS}|set('müteselsil mütemerrit istihkak istinaf muvazaa temerrüt tahakkuk konkordato kambiyo haczedilmezlik cumhurbaşkanlığı cumhurbaşkanlığ anayasa mahkeme hâkim hakim hâkimlik hakimlik meclis meclisi yönetici yönetim kanun işçi işveren işyeri vatandaşlık vatandaşlığ sözleşme kanunlar poliçe komisyoncu tacir ticaret sayıştay danıştay borç yargıtay uyuşmazlık uyuşmazlığ hak hukuk haklar mahkemesi kaymakamlık denklik kpss hmgs smmm'.split())
SUFFIX=re.compile(r"(?:['’]?(?:ler|lar|nın|nin|nun|nün|dan|den|tan|ten|da|de|ta|te|a|e|ı|i|u|ü|yı|yi|yu|yü|na|ne|nda|nde|ndan|nden|yla|yle|ın|in|un|ün|si|sı|su|sü|dir|dır|dur|dür|ni|nı|nun|nün)){0,4}")
def known(term):
    s=tr(term)
    return any(s.startswith(w) and SUFFIX.fullmatch(s[len(w):]) for w in LEGAL)
def legal_checks(x):
    return [term for term in x.get('terms',[]) if not known(term)]
CRIT=re.compile(r"%?\d+(?:[.,/:]\d+)*%?|\b(?:en\s+(?:az|çok|fazla)|\w*(?:doğru|yanlış|değil|olamaz|olabilir|yapılabilir|yapılamaz|mez|maz|mamak|memek|ma[dy]ı|me[dy]i|süre)\w*|(?:saat|gün|hafta|yıl|ay|dakika|madde)(?:ler|lar|lük|lik|lık|luk|ün|un|ın|in|dan|den|dır|dir|tir|ten|tan|si|yi|ü|i|ı|a|e|de|da)?)\b")
def critical(s):return tuple(CRIT.findall(tr(canon(s))))
def conflict(text,readings):
 return any(critical(text)!=critical(r) for r in readings if r)

MARK=re.compile(r'(?<!\w)(?:[ABCDE]|©|CO|GC|Cc|GO)\s*\)')
def options(text,orders=()):
    ms=list(MARK.finditer(text));seq=''.join(m[0][0] if len(m[0].strip())==2 and m[0][0] in 'ABCDE' else '?' for m in ms)
    if seq!='ABCDE' and not (seq=='AB?DE' and 'ABCDE' in orders):return None
    fields=[canon(text[m.end():ms[i+1].start() if i<4 else None]) for i,m in enumerate(ms)]
    return fields if valid_options(fields) else None
def valid_options(fields):
 return len(fields)==5 and len({tr(canon(s)) for s in fields})==5 and all(s.strip() and not re.search(r'(?i)çözüm\s*[:.]|cevap\s*[A-E]\b',s) for s in fields)
def roman_ok(stem,choices):
 nums=['I','II','III','IV','V','VI','VII','VIII','IX','X']
 marks=re.findall(r'(?<!\w)([IVXİıl1|]{1,6})\s*[-–—.)]\s+',stem)
 items=' '.join(choices)
 refs=set(re.findall(r'(?<!\w)[IVX]+(?!\w)',items))
 if not refs and not any(s in nums for s in marks):return True
 if len(marks)<2 or nums[:len(marks)]!=marks:return False
 return refs.issubset(marks) and not re.search(r'(?<!\w)[IVXİıl1|]*[İıl1|][IVXİıl1|]*(?!\w)',items)

def source_answer(text,external=None):
    root=BONUS.split(text,1)[0]
    if INVALID.search(root) or re.search(r'(?i)(?:iptal edil|birden (?:fazla|çok) doğru|cevabı yok|iki doğru)',root):return None
    hits=[m[1].upper() for m in ANS.finditer(root)]
    if len(hits)!=1 or (external and external!=hits[0]):return None
    return hits[0]
def answer_ok(x,extra=None):
    a=x['audit'];r=x['row'];c=r.get('correct')
    if type(c)!=int or c not in range(5) or x['answer']!='ABCDE'[c]:return False
    keys=[v['keys'] for v in a['sources'].values() if v['keys']]
    if extra:keys+=[[extra]]
    return len(keys)>=2 and all(v==[x['answer']] for v in keys)

def solution(x,blocks=None,independent=None):
    if x.get('table'):return ''
    texts=blocks or [x.get('row',{}).get('explanation','')]
    t=' '.join(s.strip() for s in texts).strip()
    if not t or (blocks and (not independent or canon(t)!=canon(independent))):return ''
    if risk(t) or re.search(r'(?i)\b(?:tablo\w*|şema\w*|cetvel\w*)\b|[┼│─→]|\t|\S {4,}\S',t):return ''
    if not blocks and x.get('origin')!='visual' and not x.get('solution_preview'):return ''
    return t
def exam_record(k,x):
 f=Path('head12')/(uid(k,x)+'.json')
 if not f.exists():return None
 d=get(f)
 if not d['matched']:return None
 a=d['first'];b=d['second']
 if a['year']!=b['year'] or not header(a['title']) or not 1900<=a['year']<=2026:return None
 if any(v.get('year') and v['year']!=a['year'] for v in x['audit']['sources'].values()):return None
 return a['year'],a['title']
def duplicates(allrows):
    out=collections.defaultdict(list);seen={};lookup=collections.defaultdict(set)
    def tokens(t):return re.findall(r'\d+(?:[.,/]\d+)*|[^\W\d_]+|%',tr(t))
    for ident,row in allrows:
        s=tuple(tokens(row['stem']));op=tuple(sorted(tuple(tokens(c)) for c in row['choices']))
        flat=s+tuple(t for c in op for t in c)
        grams=set(zip(flat,flat[1:],flat[2:]))
        correct=tuple(tokens(row['choices'][row['correct']]))
        ids=collections.Counter(i for g in grams for i in lookup[g])
        for i,n in ids.items():
            t,o,h,ans=seen[i]
            if (t,o)==(s,op):kind='duplicate' if ans==correct else 'key_conflict'
            elif (op==o and difflib.SequenceMatcher(None,s,t).ratio()>=.88) or n>=.78*len(h|grams) or (s==t and len(s)>=15):kind='similar'
            else:continue
            out[i].append((ident,kind));out[ident].append((i,kind))
        seen[ident]=(s,op,grams,correct)
        for g in grams:lookup[g].add(ident)
    return out
def vision_dispute(value,vision):
    # Local recognition models can raise an alert; they may never supply a replacement.
    if not value:return 'missing'
    if not vision:return 'no_evidence'
    if conflict(value,vision):return 'critical_check'
    if any(canon(value)==canon(v) for v in vision):return 'supported'
    if risk(value) or all(difflib.SequenceMatcher(None,canon(value),canon(v)).ratio()<.9 for v in vision):return 'text'
    return 'uncertain'
def vision_pilot():
    sets=[get('lab12/'+m+'.json') for m in ('BelgeX','Paddle','Easy')]
    result=collections.Counter()
    for row,a,b in zip(*(s['details'] for s in sets)):
        assert row[:2]==a[:2]==b[:2]
        for j in range(6):
            result[vision_dispute(row[3][j],[a[3][j],b[3][j]]),j in row[2]]+=1
    return result
from copy import deepcopy
def evaluate(k,x,neighbors=(),extra=None):
    obj=deepcopy(x);a=obj['audit'];r=obj.get('row');ident=uid(k,obj)
    if not r:return obj
    r['active']=False;r['explanation']=solution(obj)
    a['previous']=a['status'];a['related']=list(neighbors);why=set(a['issues'])
    ev=a['evidence']
    info=exam_record(k,x)
    if info and not r.get('exam_year') and not r.get('exam_name'):
        r['exam_year'],r['exam_name']=info;ev['exam']=['line','repeat']
        why-=set(['exam','header_check']);a['changed'].append('exam12')
    f=Path('fields12')/(ident+'.json')
    data=[get(f)] if f.exists() and pending(x) else []
    data+=extra or []
    for v in data:
        key=v['field']
        if key not in LABELS:continue
        existing=([r['stem']]+r['choices'])[LABELS.index(key)]
        if v['matched'] and v['confidence']>=.70 and canon(v['value'])==canon(existing):
            src=v.get('engine','field12')
            if src not in ev[key]:ev[key].append(src)
        elif v['value'] and v['confidence']>=.86 and conflict(existing,[v['value']]):why.add('critical_check')
    a['uncertain']=[f for f in LABELS if len(set(ev[f]))<2]
    if not a['uncertain']:why.discard('field_check')
    else:why.add('field_check')
    if not answer_ok(obj):why.add('key_check')
    if legal_checks(obj):why.add('legal_spelling')
    if not valid_options(r['choices']):why.add('choices')
    if not roman_ok(r['stem'],r['choices']):why.add('roman')
    if neighbors:why.update(t for _,t in neighbors)
    why.update(guard(r))
    body=' '.join([r['stem']]+r['choices'])
    if risk(body) or re.search(r'(?i)\b(?:\d+(?:tarihli|gün|saat|yıl|ay)|bir(?:kimse|kişi|şirket|işçi|kanun|ülke|yabancı|anonim)|topluiş|işkanunu|türkticaret|türkvatandaşı|kanununa[gğ]öre|yukarıdakiifade|[a-zçğıöşü]+sözleşmesi(?:nin|ne)?)\w*\b',body):why.add('text')
    if not ev['exam']:why.add('header_check')
    if not ev['order']:why.add('choices')
    if not r.get('exam_year') or not r.get('exam_name'):why.add('exam')
    score=round(100*sum(len(set(ev.get(f,[])))>=(1 if f in ('order','exam') else 2) for f in LABELS+['order','exam','answer'])/9)
    a['score']=score
    if score<98 and not why:why.add('field_check')
    a['status']='metadata' if not r['exam_year'] or not r['exam_name'] else 'review' if why else 'candidate'
    a['issues']=sorted(why)
    return obj
def measure():
    counts=collections.defaultdict(collections.Counter)
    for r in get('lab12/refs.json'):
        k=r['k'];x=next(x for x in records(k) if x['page']==r['p'] and x['number']==r['n'])
        z=evaluate(k,x)
        c=counts[r['phase']];c['total']+=1
        if z['audit']['status']=='candidate':
            c['passed']+=1;row=z['row']
            c['wrong_key']+=int(z['answer']!=r['ref'][-1])
            for s,t in zip([row['stem'],*row['choices']],r['ref']):
                c['fields']+=1;c['exact']+=int(canon(s)==canon(t))
    return dict(counts)

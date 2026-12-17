"""Hukuk Arena 14.5. Meaning-sensitive OCR review, never a legal opinion or correction."""
from spelling144 import DIR,DEST,OUT,HERE,ROOT,Path,F,sha,read,save,plain,low,Counter,re
from difflib import SequenceMatcher
from functools import lru_cache
import csv

TARGET=Path('audit145')
TERMS="""anayasa mahkemesi|bakanlar kurulu|cumhurbaşkanı|büyük millet meclisi|meclis|iş kanunu|iş sözleşmesi|iş güvencesi|toplu iş sözleşmesi|kıdem tazminatı|ihbar tazminatı|ara dinlenmesi|dinlenme süresi|fazla çalışma|sendika|işveren|işçi|işyeri|işletme|ticaret sicili|haksız rekabet|ticaret unvanı|ticari işletme|anonim şirket|limited şirket|kolektif şirket|komandit şirket|adi şirket|imza devri|yetki devri|imza yetkisi|hak ehliyeti|fiil ehliyeti|hak ve fiil ehliyeti|hak düşürücü süre|zamanaşımı|müteselsil sorumluluk|mutlak butlan|kesin hükümsüzlük|temyiz|itiraz|istinaf|iptal|fesih|kabul|ret|rıza|rehin|ciro|nama yazılı|hamiline yazılı|emre yazılı|ödeme yeri|poliçe|çek|bono|keşideci|ciranta|lehtar|hamil|borçlu|alacaklı|millî hukuk|milli hukuk|yabancılık unsuru|mutad mesken|mutat mesken|vatandaşlık|lex loci|lex fori|lex causae|lex arbitri|kamu düzeni|görevli mahkeme|yetkili mahkeme|tahkim|tenfiz|tanıma|dava şartı|yürürlüğe girme|yürürlükten kaldırma""".split('|')
def pattern(s):return re.compile(r'(?<!\w)(?:'+s+r')(?!\w)')
LEX=re.compile(r'\b(?:'+'|'.join(sorted(TERMS,key=len,reverse=True))+r')\w*')
JOIN=re.compile(r'\b(?:'+'|'.join(sorted([t.replace(' ','') for t in TERMS if ' 'in t],key=len,reverse=True))+r')\w*')
POL=pattern(r'değil\w*|olamaz\w*|yanlış\w*|doğru\w*|yok\w*|hariç|mümkün|zorunlu\w*|yasak\w*|\w+(?:maz|mez|mamaktadır|memektedir|mayan|meyen|madığı|mediği|malıdır|melidir|abilir|ebilir)')
SCOPE=pattern(r'en az|en çok|en fazla|en geç|en erken|yalnızca|yalnız|sadece|ancak|tümü|hepsi|hiçbiri|her biri|mutlaka|kural olarak|istisna\w*|önce|sonra|veya|yahut|ve')
NUMBER=re.compile(r'(?:%|‰)?\s*\d+(?:[.,/:–-]\d+)*')
DATE=pattern(r'\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{1,2}:\d{2}|ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık')
NUMWORD=r'bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin'
UNIT=r'iş günü|gün|hafta|ay|yıl|sene|saat|dakika'
TIME=re.compile(r'\b(?:\d+|(?:'+NUMWORD+r')(?: (?:'+NUMWORD+r'))*)\s*(?:'+UNIT+r')(?:lık|lik|luk|lük|dır|dir|tir|tır|dan|den|da|de|in|ın|un|ün|a|e|ı|i|u|ü|ya|ye|lük|lik|lık|lük|lar|ler|dur|dür|e kadar|yi|yı|ünde|inde|ında|ten|tan|te|ta)?\b')
LAW=re.compile(r'\b(?:\d+\s*sayılı|(?:m\.|md\.|madde)\s*\d+(?:/\d+)*|\d+\.?\s*(?:inci|ıncı|üncü|uncu)?\s*madde\w*|tck|hmk|cmk|ttk|tbk|möhuk|iik)\b')
PARTY=pattern(r'[A-HK-PR-UXYZÜ]\d*|A\.?Ş\.?|Ltd\.?|TBMM|AYM|YÖK|YSK')
ROM=pattern(r'[IVX]{1,6}')
RATIO=re.compile(r'%\s*\d+(?:[.,]\d+)?|\d+\s*/\s*\d+|\b(?:yüzde|binde|yarısı|çoğunluk\w*|üçte|beşte|dörtte|onda)\b')
def extract(t):
    t=re.sub(r'(?<=[a-zçğıöşü])-\s+(?=[a-zçğıöşü])','',plain(t));s=low(t)
    result={k:[x.strip() for x in p.findall(s)] for k,p in (
        ('polarity',POL),('scope',SCOPE),('date',DATE),('duration',TIME),('law',LAW),
        ('number',NUMBER),('ratio',RATIO),('concept',LEX))}
    result['party']=PARTY.findall(t);result['roman']=[v for v in ROM.findall(t)if v!='X' or re.search(r'\bIX\b|X\.',t)]
    return result

def anomalies(t,f):
    s=low(t);out=set()
    if re.search(r'\bAile\s+(?:[A-ZÜÇŞÖĞİ]\b|[A-ZÜÇŞÖĞİ]\w+\s+arasında)',t):out.add('party_join')
    if re.search(r'\b(?:deği[l1]d[iı]r|yanl[iı]şt[iı]r|ol[aâ]ma[z2])\b',s) and not re.search(r'\b(?:değildir|yanlıştır|olamaz)\b',s):out.add('polarity_shape')
    if JOIN.search(s):out.add('joined_term')
    if re.search(r'\b(?:9[6o]|o[o0])\s*\d{1,3}\b',s):out.add('percent_shape')
    if re.search(r'\b(?:[IlO]\d+|\d+[IlO])\s*(?:gün|ay|yıl|TL|hafta|saat|sayılı)\b',t):out.add('number_shape')
    if re.search(r'\b\d+(?:sayılı|tarihli|madde\w*|gün\w*|hafta\w*|ay|yıl\w*|tl)\b',s):out.add('number_join')
    if re.search(r'\b(?:enaz|ençok|enfazla|engeç|hiçbiri?si|değil[dt]ır|degi[l1]dir|yanlistir|yanlıstır|o[l1]arnaz)\b',s):out.add('scope_shape')
    if re.search(r'\b(?!Aile\b)[A-ZÜÇŞÖĞİ](?:ödeme|İthalat|Şirketi|Partisi|Derneği|Anonim|Limited|ile|veya|Bankası)\b',t):out.add('party_join')
    if re.search(r'\b(?:medlis|dirienme|milfi hukuk|yabancilik|iştetemez|mahkerne|itirazın ipta[l1]i[1i])\b',s):out.add('term_shape')
    roman=re.sub(r'^(?:Yalnız|Sadece)\s+', '',t)
    if f!='stem' and len(t)<40 and re.fullmatch(r'(?:Yalnız |Sadece )?[IlLıiİ1!VvXx,.\sHe]+',t) and re.search(r'[1!lıiİL]|^ve ',roman) and re.search(r've|[IV!]',t):out.add('roman_shape')
    if f=='stem' and re.search(r'(?:^|\s)(?:İL|Il|ll|ill|1!|İİ)\.\s',t):out.add('roman_shape')
    return out

def comparable(a,b):
    if not b or a==b or len(b)>len(a)*1.45+8 or re.search(r'(?i)\b(?:çözüm|cevap)\s*:',b):return False
    if b.startswith(a+' ') and re.fullmatch(r'[\W_]*[a-zçğıöşü]?[\W_]*',b[len(a):]):return False
    return len(a)<=25 or SequenceMatcher(None,a,b,autojunk=False).ratio()>=.78

def inspect(t,f,reads):
    t=plain(t);sig=extract(t);flags=anomalies(t,f);diff=[];ignored=[]
    for src,other in reads.items():
        b=plain(other or '')
        if b==t:continue
        if re.match(r'^[OGC©£]{1,2}\)\s*',b) and re.sub(r'^[OGC©£]{1,2}\)\s*','',b)==t:
            ignored.append(src);continue
        if b.startswith(t+' ') and re.fullmatch(r'\s+[A-ZİÜĞŞÇÖ|©]',b[len(t):]) and not re.search(r'\b(?:ve|veya|yalnız)$',low(t)):
            ignored.append(src);continue
        if not comparable(t,b):ignored.append(src);continue
        alt=extract(b)
        changes={k:[v,alt[k]]for k,v in sig.items()if v!=alt[k]}
        if changes:diff.append(dict(source=src,changes=changes))
    kinds=sorted({k for d in diff for k in d['changes']})
    return dict(markers=sorted(flags),differences=diff,ignored=ignored,types=kinds,alert=bool(flags or kinds))

def run():
    TARGET.mkdir(exist_ok=True)
    meta=read(HERE/'run.json')
    for path,name in [(DIR/'snapshot.json','snapshot'),(DEST/'checked.json','input'),(OUT/'layout.json','layout'),(ROOT/'spelling144.py','code')]:
        if sha(path)!=meta[name]:raise ValueError('Changed input '+str(path))
    def index(path):
        values=read(path);d={o['id']:o for o in values}
        if len(values)!=len(d):raise ValueError('Duplicate ID')
        return d
    db=index(DIR/'snapshot.json');raw=index(DEST/'checked.json');geom=index(OUT/'layout.json');old=index(HERE/'review.json')
    if not db.keys()==raw.keys()==geom.keys()==old.keys():raise ValueError('Inventory')
    counts=Counter();types=Counter();results=[];scope=Counter()
    with open(TARGET/'queue.csv','w',encoding='utf-8-sig',newline='')as stream:
        w=csv.writer(stream,delimiter=';');w.writerow(['ID','Kaynak','Alan','Kapsam','Biçim','Okuma farkı','14.4 önceliği','Yayın'])
        for i,q in db.items():
            a=raw[i];o=geom[i];prev=old[i]
            if len({r['uid']for r in (a,o,prev)})!=1 or any(r['publish']for r in (a,o,prev)):raise ValueError(i)
            key=a['answer'];fields={};issues=[]
            if key['db'] not in list('ABCDE') or key['extracted']!=key['db']:issues.append('answer_check')
            if not a['uid']:issues.append('source_missing')
            for f,t in zip(F,[q['stem'],*q['choices']],strict=True):
                variants=dict(a['fields'][f]['reads'])
                if f in o.get('fields',{}):variants['layout']=o['fields'][f]
                z=inspect(t,f,variants);fields[f]=z;counts['fields']+=1
                z['prior']=prev['fields'][f]['priority']
                if z['alert']:
                    counts['alert_fields']+=1;counts['new_fields']+=int(not z['prior'])
                    types.update(z['markers']+z['types'])
                    w.writerow([i,a['uid'],f,q['stage'],','.join(z['markers']),','.join(z['types']),int(z['prior']),0])
            if any(v['alert']for v in fields.values()):counts['alert_questions']+=1;scope[q['stage']]+=1
            if 'answer_check' in issues:counts['answer_check']+=1
            results.append(dict(id=i,uid=a['uid'],stage=q['stage'],issues=issues,answer=key,fields=fields,risks=prev['risks'],publish=False))
    save(TARGET/'review.json',results)
    stats=dict(records=len(results),counts=dict(counts),by_type=dict(types),by_stage=dict(scope),code=sha(__file__),prior=sha(HERE/'review.json'))
    save(TARGET/'summary.json',stats);print(stats)
if __name__=='__main__':run()

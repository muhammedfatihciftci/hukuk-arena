"""PDF Engine 14.2. Offline, read-only evidence review. No publication API."""
from region142 import OUT,priority
from audit141 import DIR,ROOT,F,KEYS,read,save,sha,token,plain,compact,low,spell,diff,ratio,measure
import re,csv,os,sys
from pathlib import Path
from collections import Counter,defaultdict
from difflib import SequenceMatcher

def dictionary(rows,exclude):
    custom=os.getenv('TR_DIC')
    path=Path(custom) if custom else Path(os.getenv('CommonProgramFiles','C:/Program Files/Common Files'))/'Adobe/Acrobat/DC/Linguistics/Providers/Plugins2/AdobeHunspellPlugin/Dictionaries/tr_TR/tr_TR.dic'
    if custom and not path.is_file():raise FileNotFoundError(path)
    lex=set('lex loci fori causae arbitri contractus protectionis rei sitae delicti commissi ara dinlenmesi kişi kişinin hak ehliyeti ile ve bir ilk tarihli satın alması alışveriş yapması banka ticaret imza devri son aldığı şirketi ihracat ithalat çalışma saat kamu işçi işveren işçinin kanun ilgili iş günü hizmet en fazla az ücret izin hakkı karar tarih sayılı başvuru süresi süre içinde süreyle tarihinden itibaren geçerli'.split())
    if path.is_file():
        with path.open(encoding='utf-8-sig') as file:
            for line in file:
                s=line.strip().split('/')[0]
                if s.isalpha():lex.add(s.translate(str.maketrans('Iİ','ıi')).lower())
    lex.update({'işveren','işverene','işverenler','meclis','mecliste','kurum','kuruluşların'})
    cnt=Counter()
    for q in rows:
        if q['id'] not in exclude and q['stage']=='ready':
            cnt.update(set(re.findall(r'[^\W\d_]+',low(' '.join([q['stem'],*q['choices']])))))
    lex.update(w for w,n in cnt.items() if n>=3)
    return lex,sha(path) if path.is_file() else None

def flags(s,words,field='stem',stem=''):
    marks=spell(s).copy()
    if 'apostrophe' in marks and '‘' in s:
        clean=re.sub(r'‘[^‘’]+’','',s)
        if 'apostrophe' not in spell(clean):marks.discard('apostrophe')
    if re.search(r'(?i)\b[A-E]\s+(?:seçeneği|şıkkı)\s+(?:doğru|yanlış|hatalı|doğrudur|yanlıştır)\b|\b(?:doğru cevap|çözümü|cevap anahtarı)\s*[:=]',s):marks.add('explanation_leak')
    if re.search(r'(?<=\w)[#*~|]{1,3}(?=\w)|[§©#]{2,}',s):marks.add('symbol_noise')
    if re.search(r'\b(?:gün|hafta|ay|yıl|saat|süre|süresi)\s+(?:içind|sonund|öncesind|içerisind|boyunc|sonrasi)\b',low(s)):marks.add('truncated_suffix')
    if re.search(r'\b(?:bir|her)(?:kimse|kişiye|kimlerin|türlü|süre|tarih|taraf|işveren|işçi|çalışan)\w*',low(s)):marks.add('determiner_join')
    if re.search(r'\b(?:en geç|en erken|itibaren) Saat \d',s,re.I) and ' Saat ' in s:marks.add('case_check')
    if re.search(r'\d{2,}(?:tarihli|yılında|sayılı|gün|yıl|hafta|aylık|maddesi)\b',s,re.I):marks.add('number_join')
    if re.search(r'\b(?:lex|ius)(?:loci|fori|causae|arbitri|gentium|cogens|sanguinis|soli)\b',low(s)):marks.add('latin_join')
    if re.search(r"(?i)\b(?:hak|fiil|borç|kişi|ceza|usul)ve(?:fiil|hak|ceza|borç|usul|kişi)\w*",s):marks.add('triple_join')
    if re.search(r'(?<!\w)(?:[İiLl1Hı]{1,4}|[IV]+[lİı1]+)\.\s+(?=[A-ZÇÖÜĞŞİ])',s) and re.search(r'\b(?:IV|II|İL|Hi|ll)\.',s):marks.add('roman_noise')
    if field!='stem' and re.search(r'\b(?:II|IV|III|İL|Hi)\.',stem) and re.fullmatch(r'[\sIVX1İliıLNnHveYaz,.-]{1,42}',s):
        if not re.fullmatch(r'(?:Yalnız(?:ca)? )?[IVX]+(?:(?:, | ve | veya | - )[IVX]+)*',s):marks.add('roman_option')
    if re.search(r'\b(?:dirienme|dınlenme|milfi|huku[kx]u[nm]a[ıi]|yükiümlü|yaniış|yanlıs|işçlnin)\b',low(s)):marks.add('ocr_noise')
    if re.search(r'\b(?:yıllık|ücretli|ücretsiz)\s+izine\b',low(s)):marks.add('suffix_check')
    if re.search(r'\. [a-zçğıöşü]$|[.!?] [|©]$',s):marks.add('trailing_noise')
    if re.search(r'\b(?:saat|itibaren|kadar|en geç) [Ss]aat\b',s) and ' Saat ' in s:marks.add('case_check')
    if re.search(r'(?i)\b(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on)(?:yıl|gün|hafta|saat|ay)(?:dır|dir|dur|dür|lık|lik|luk|lük|dan|den|da|de|ı|i)?\b',s):marks.add('duration_join')
    if re.search(r'(?<=[a-zçğıöşü])\.(?:da|de|ve|ile|için|bir|bu)\b|\w\s+[-–—](?=[a-zçğıöşü])',s):marks.add('separator')
    if re.search(r'\b(?:ahlak|hak|usul|kanun|mal|iflas|ceza|hukuk|süre|şekil)ve[a-zçğıöşü]{3,}\b',low(s)):marks.add('conjunction_join')
    if field!='stem' and re.search(r'\S\s+[a-zçğıöşü]$',s) and not re.search(r'(?i)\b(?:madde|bendi|bent|fıkra|şık|seçenek|sınıfı)\s+\w$',s):marks.add('single_noise')
    for w in re.findall(r'[^\W\d_]{6,}',low(s)):
        if w in words or re.match(r'^(?:başkanvekil|milletvekil|başvuru|başkent|başbakan|vatandaş|işyer|anayasa|cumhurbaşkan|borçlusu|bakanlar|sözleşmesi|işverenin|başsavcı|yönetmelik|hükümsüz|çalışanlar)',w):continue
        for j in range(3,len(w)-2):
            if w[j:] in {'dan','den','nın','nin','nun','nün','lar','ler','dır','dir','tan','ten','lik','lık','leri','ları','nda','nde','sı','si','mak','mek','yla','yle','dan','nin','sının','sinin'}:continue
            if w[:j] in words and w[j:] in words and (w[:j] in {'ara','son','hak','bir','imza','satın','ödeme','üstün','işçi','kamu','alışveriş','hafta','tüm','fazla','ticaret','işveren','sözleşme','kanun','kişi','devlet','ücret','yıllık','işin'} or (j>=5 and len(w)-j>=5 and re.match(r'^(?:karşılığ|üretim|sened|senet|rekabet|doğum|olarak|yerin|sözleşme|işlem|süre|çalışma|tarih|hakk|karar|şirket|başvuru|ödeme|gereğ|talep|sayı|düzen|borç|zaman)',w[j:]))):
                marks.add('dictionary_join');break
    if re.search(r'\s[-–—,;:]\s*\Z',s):marks.add('loose_end')
    if re.search(r'\b\d+(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık|saat|hafta|gün|ay|yıl|dakika|işçi|kişi|tarih|yüzde)\w*\b',low(s)):marks.add('numeric_boundary')
    if re.search(r'\b[A-ZÇĞİÖŞÜ](?:ve|veya|ile|ya da)[A-ZÇĞİÖŞÜ]\b|\b[A-ZÇĞİÖŞÜ],\s*[A-ZÇĞİÖŞÜ](?:den|dan|nin|nın|ye|ya|de|da)\b',s):marks.add('party_boundary')
    if re.search(r'\b(?:[a-zçöüğış]{3,} (?:[ışğçüö]|i|ı) [a-zçöüğış]{3,}|[a-zçöüğış]{4,} (?:[ıiİlğ|]{1,3}|[©#]))(?:\s|\Z)',s):marks.add('orphan_glyph')
    if re.search(r'\b(?:iş|ara|pay|ortak|işçi|işçinin|hak|suç|görev|kamu|tüzel|gerçek|idari|ceza|ticari)(?:günü|günleri|dinlenme|sahib|sahip|durum|işlen|mahkeme|karar|sorumlu|yargı|tüketici|sözleşme|yapma|zamanaşımı|gereği|hakkı|hukuku|tarafından|tazminat)\w*\b',low(s)):marks.add('legal_boundary')
    if field!='stem' and len(s)<46 and re.search(r'\b(?:II|IV|III|VI|V)\b',s) and re.search(r'(?:\b[1ılİiL!|]{1,4}(?=\s|,|\Z)|[|!])',s):marks.add('roman_shape')
    return marks

def duplicates(rows):
    roots=defaultdict(list)
    for q in rows:roots[compact(q['stem'])].append(q)
    out={}
    for group in roots.values():
        for a in group:
            peers=[]
            for b in group:
                if a['id']==b['id']:continue
                opts=lambda q:[plain(v) for v in q['choices']]
                x,y=opts(a),opts(b)
                if sorted(x)!=sorted(y) or plain(a['stem'])!=plain(b['stem']):status='different_content'
                elif len(set(x))!=5 or x[a['correct']]!=y[b['correct']]:status='answer_conflict'
                elif x!=y:status='reordered'
                else:status='exact'
                peers.append([b['id'],status])
            if peers or a['duplicate']:out[a['id']]=peers
    return out

def review(q,raw,reg,words,peers,old):
    fields=dict(zip(F,[q['stem'],*q['choices']]))
    result={};risk=set();suggest={}
    for f,s in fields.items():
        findings=flags(s,words,f,q['stem'])
        if findings:risk.add('text')
        readings={name:v[f] for name,v in raw.get('sources',[]) if v.get(f)}
        r=reg.get('fields',{}).get(f,{})
        if r.get('text'):readings['region']=r['text']
        same=[k for k,v in readings.items() if plain(v)==plain(s)]
        # Compare individual tokens against alternative reads, not a majority of scales.
        for other in set(readings.values()):
            if plain(s)==plain(other):continue
            a=low(s);b=low(other)
            if a.replace(' ','')==b.replace(' ','') and len(b.split())>len(a.split()):
                joined=set(a.split())-set(b.split())
                if any(w.isalpha() and len(w)>5 and w not in words and not re.match(r'^(?:başkanvekil|cumhurbaşkan|işveren|milletvekil|başvur|işyer)',w) for w in joined):
                    findings.add('spacing_conflict')
            lefttokens=re.findall(r'[^\W\d_]+',a)
            righttokens=re.findall(r'[^\W\d_]+',b)
            if len(lefttokens)==len(righttokens):
                for before,after in zip(lefttokens,righttokens):
                    if before!=after and len(before)>=5 and before not in words and after in words and len(before)==len(after) and sum(x!=y for x,y in zip(before,after))==1:
                        findings.add('letter_conflict')
        if findings:risk.add('text')
        changes={k:sorted(diff(s,v)) for k,v in readings.items() if plain(v)!=plain(s)}
        # Separate token-level OCR disagreements from generic spelling rules.
        left=re.findall(r'[^\W\d_]+',low(s))
        right=re.findall(r'[^\W\d_]+',low(r.get('text','')))
        if len(left)==len(right) and left!=right:
            for a,b in zip(left,right):
                if a!=b and len(a)>=5 and a not in words and b in words and SequenceMatcher(None,a,b).ratio()>=.72:
                    risk.add('word_conflict')
        if not same:risk.add('unmatched_field')
        if r and r['min_conf']<.8:risk.add('low_confidence')
        if not reg:risk.add('not_sampled')
        elif not r:risk.add('no_region')
        if r and 'region' not in same:risk.add('region_difference')
        if any(set(d)&{'polarity','scope','number','duration','roman','person','law','term'}for d in changes.values()):risk.add('protected_difference')
        # Suggest only a witnessed, unambiguous spacing variant. Never mutate text.
        variants={plain(v) for v in readings.values() if plain(v)!=plain(s) and plain(v).replace(' ','')==plain(s).replace(' ','') and not flags(v,words,f,q['stem'])}
        if findings-{'spacing_conflict'} and len(variants)==1 and findings <= {'dictionary_join','glued','spacing_conflict','number_join','determiner_join','legal_boundary','numeric_boundary','latin_join'}:
            proposal=next(iter(variants))
            # A spelling proposal cannot change a number, quote, hyphen or legal token.
            if len(proposal)>len(plain(s)) and not re.search(r'[|#©]',proposal) and not findings & {'explanation_leak','roman_noise','roman_option'}:
                suggest[f]=proposal
        result[f]=dict(flags=sorted(findings),matching=same,changes=changes,reads=readings,confidence=r.get('min_conf'))
    if old.get('answer_source')!=old['key']:risk.add('key_mismatch_or_unknown')
    if any('conflict' in v for values in old['flags'].values() for v in values):risk.add('source_conflict')
    if peers or q['duplicate']:risk.add('duplicate_review')
    if q['issues'] or q['reports'] or old.get('visual',{}).get('bad'):risk.add('prior_alert')
    if old['flags']['year'] or not q['title']:risk.add('metadata')
    if 'cache_version_unconfirmed' in old['signals']:risk.add('cache_unconfirmed')
    if not q['fresh']:risk.add('stale')
    if q['stage']!='ready':risk.add('not_verified')
    if q['held']:risk.add('held')
    if not old['law_evidence']:risk.add('law_evidence_missing')
    return dict(id=q['id'],uid=q['uid'],stage=q['stage'],fields=result,peers=peers,suggestions=suggest,
        risks=sorted(risk),source=dict(linked=bool(q['uid']),region_equal=sum('region' in v['matching'] for v in result.values()),family='single_book'),
        answer=dict(db=old['key'],extracted=old['answer_source'],independent='unknown'),
        law=dict(reference_detected=old['law_evidence'],current_check='unknown'),publish=False)
def run():
    rows=read(DIR/'joined.json')
    snapshot=read(DIR/'snapshot.json')
    if len(rows)!=len(snapshot) or any(any(q.get(k)!=v for k,v in a.items()) for a,q in zip(snapshot,rows)):raise ValueError('Snapshot mismatch')
    old={a['id']:a for a in read(DIR/'audit.json')}
    raw={f"{a['k']}-{a['p']}-{a['n']}":a for a in read('diff13.json')}
    blind=read(OUT/'blind.json');split=read(DIR/'split.json')
    words,h=dictionary(rows,{q['id'] for q in blind+split}|priority())
    peers=duplicates(rows);out=[]
    books=read(ROOT/'books.json')
    for k in KEYS.values():
        if sha(k+'.pdf')!=books[k]['sha']:raise ValueError('source changed')
    for q in rows:
        path=OUT/'regions'/(str(q['uid'])+'.json')
        reg=read(path) if path.exists() else {}
        if reg and (reg['uid']!=q['uid'] or reg['pdf_sha']!=books[q['k']]['sha']):raise ValueError('region mismatch')
        out.append(review(q,raw.get(q['uid'],{}),reg,words,peers.get(q['id'],[]),old[q['id']]))
    save(OUT/'audit.json',out)
    focus=[o for o in out if o['id'] in priority()]
    with open(OUT/'priority.csv','w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file,delimiter=';');w.writerow(['ID','PDF-sayfa-soru','Görüntü ile birebir okuma sayısı','Alan uyarıları','İnceleme nedenleri','Kitap anahtarı','Kayıt anahtarı'])
        for o in focus:w.writerow([o['id'],o['uid'],o['source']['region_equal'],','.join(f for f,v in o['fields'].items() if v['flags']),','.join(o['risks']),o['answer']['extracted'],o['answer']['db']])
    def counts(seq):
        return dict(n=len(seq),risks=Counter(x for o in seq for x in o['risks']),equal=Counter(o['source']['region_equal'] for o in seq),suggestions=sum(len(o['suggestions'])for o in seq))
    stats=dict(snapshot=sha(DIR/'snapshot.json'),region_module=sha(ROOT/'region142.py'),code=sha(__file__),dictionary=h,blind=sha(OUT/'blind.json'),sample=counts(focus),all=counts(out),duplicates={k:v for k,v in peers.items() if next(q['duplicate'] for q in rows if q['id']==k)})
    save(OUT/'stats.json',stats)
    print(stats['sample'])
if __name__=='__main__':run()

"""Legal evidence index. Read-only for game and human verification data."""
import re, hashlib, sys, importlib, unicodedata
from collections import defaultdict, Counter
from urllib.request import Request,urlopen

TITLES={'2709':r'anayasa','5237':r'\btck\b|türk ceza kanun','5271':r'\bcmk\b|ceza muhakemesi kanun',
'6100':r'\bhmk\b|hukuk muhakemeleri kanun','6098':r'\btbk\b|türk borçlar kanun','4721':r'\btmk\b|türk meden[iî] kanun',
'6102':r'\bttk\b|türk ticaret kanun','2004':r'\biik\b|icra ve ifl[aâ]s kanun','2577':r'\biyuk\b|idari yargılama usulü kanun',
'657':r'devlet memurları kanun','213':r'vergi usul kanun|\bvuk\b','193':r'gelir vergisi kanun','5520':r'kurumlar vergisi kanun',
'3065':r'katma değer vergisi kanun','5718':r'\bmöhuk\b','4857':r'\biş kanun'}
NEG=r'\b(?:değil\w*|yanlış\w*|hariç|\w+(?:maz|mez|mayan|meyen|mamalı|memeli|amayan|emeyen)\w*)\b'
UNIT=r'\b(?:\d+(?:[.,]\d+)*|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|doksan|yüz|bin)\s*(?:iş\s*)?(?:gün|ay|hafta|yıl|saat|yaş|lira|tl|yüzde)\b|%\s*\d+(?:[.,]\d+)?'
HEADER=re.compile(r'(?im)^[ \t]*(?:(ek|geçici|mükerrer)\s+)?madde\s+(\d{1,4}(?:/[a-z])?)\s*[-–—.:)]')
def norm(s):
    return ' '.join(unicodedata.normalize('NFC',s or '').translate(str.maketrans('Iİ','ıi')).lower().split())
def grams(text):
    w=re.findall(r'\w+',norm(text))
    for i in range(len(w)-8):
        yield ' '.join(w[i:i+9])
def articles(pages):
    raw='\n'.join(pages).replace('\r','')
    heads=list(HEADER.finditer(raw))
    nums=Counter(norm(m[2]) for m in heads if not m[1])
    for i,m in enumerate(heads):
        k=norm(m[2])
        if m[1] or nums[k]!=1:continue
        part=raw[m.end():heads[i+1].start() if i+1<len(heads) else len(raw)]
        # Limit evidence to the opening of the article, omitting later sections.
        part=re.split(r'\n[ \t]*(?:\d{1,3}\s+(?:Bu |[0-9]+/)|[A-ZÇĞİÖŞÜ ]{10,}\n)',part)[0]
        part=' '.join(part.split())[:2200]
        if part:yield k,part
class Index:
    def __init__(self):
        self.text={}
        self.lookup={}
        self.sha={}
    def add(self,law,sha,pages):
        self.sha[law]=sha
        for num,body in articles(pages):
            if law=='1475' and num!='14':continue
            key=(law,num)
            self.text[key]=body
            for g in grams(body):
                if g in self.lookup and self.lookup[g]!=key:self.lookup[g]=None
                else:self.lookup[g]=key
    def match(self,q):
        stem=norm(q['stem'])
        exp=norm(q['explanation'])
        chosen=norm(q['choices'][q['correct']])
        flags=[]
        if re.search(NEG,stem):flags.append('negative')
        if any(re.search(UNIT,norm(v)) for v in [stem]+q['choices']):flags.append('quantity')
        if re.search(r'\b(?:mülga|değiştirilmiştir|yürürlükten|iptal edil|eski düzenleme)',exp):flags.append('history')
        primary=set(re.findall(r'\b(\d{2,5})\s*sayılı',stem))
        named=primary or {n for n,v in TITLES.items() if re.search(v,stem)}
        if not named:named=set(re.findall(r'\b(\d{2,5})\s*sayılı',exp)) or {n for n,v in TITLES.items() if re.search(v,exp)}
        if named-self.sha.keys():flags.append('untracked')
        if len(named)>1:flags.append('multiple')
        text=stem+' '+exp
        nums=set(re.findall(r'\b(?:madde|md\.|m\.)\s*(\d{1,4}(?:/[a-z])?)\b',text))
        nums.update(re.findall(r'\b(\d{1,4})(?:[.’\x27 ]*(?:inci|ıncı|nci|ncı|uncu|üncü|ncu|ncü))?[. ]+madde',text))
        if re.search(r'\b(?:ek|geçici|mükerrer)\s+(?:\d+|madde)',text):
            nums.clear()
            flags.append('special')
        scores=Counter(self.lookup[g] for src in (stem,exp) for g in grams(src) if self.lookup.get(g))
        cites={(n,k) for n in named for k in nums if (n,k) in self.text}
        keys={k for k,v in scores.items() if v>=3}|cites
        if len(named)==1 and nums and not cites:flags.append('article_missing')
        if named and any(k[0] not in named for k in keys):flags.append('other_law')
        refs=[]
        for k in sorted(keys,key=lambda k:(k not in cites,-scores[k],k))[:4]:
            law,num=k
            body=self.text[k]
            clean=norm(body)
            if re.match(r'^\(?(?:mülga|iptal)',clean):flags.append('repeal')
            if any(int(y)>int(q['exam_year'] or 9999) for y in re.findall(r'(?:değişik|ek|iptal)[^)]{0,55}?((?:19|20)\d\d)',clean)):flags.append('later')
            units=set(re.findall(UNIT,chosen))
            if units and not units.issubset(set(re.findall(UNIT,clean))):flags.append('quantity_missing')
            hits=[i for i,v in enumerate(q['choices']) if len(norm(v))>=22 and norm(v).strip('. ') in clean]
            if hits and q['correct'] not in hits:flags.append('other_choice')
            refs.append(dict(law=law,num=num,sha=self.sha[law],explicit=k in cites,phrases=scores[k],
                choice=q['correct'] in hits,excerpt=body[:430]))
        if not refs:state='missing_law' if 'untracked' in flags else 'no_article' if named else 'no_source'
        elif set(flags)&{'repeal','later','history','other_law','quantity_missing','other_choice','untracked'}:state='conflict'
        elif flags or len(refs)!=1 or not refs[0]['choice'] or not refs[0]['explicit'] or not refs[0]['phrases']:state='review'
        else:state='candidate'
        return dict(id=q['id'],fp=q['fp'],explanation_fp=q['explanation_fp'],refs=refs,flags=sorted(set(flags)),state=state,laws=sorted(named)[:8])
def extract(pdf):
    import pypdfium2 as pdfium
    doc=pdfium.PdfDocument(pdf)
    try:
        for i in range(len(doc)):
            page=doc[i]
            try:
                tp=page.get_textpage()
                try:yield tp.get_text_bounded()
                finally:tp.close()
            finally:page.close()
    finally:doc.close()
def run():
    api=importlib.import_module('import').API()
    meta=api.rpc('v84_sources',{})
    edition=meta['edition']
    def get(after):return api.rpc('v84_get',dict(edition=edition,after=after))
    rows=get(0)
    if not rows:return
    index=Index()
    for src in meta['sources']:
        if not re.fullmatch(r'https://www\.mevzuat\.gov\.tr/MevzuatMetin/1\.[345]\.'+re.escape(src['law'])+r'\.pdf',src['url']):raise ValueError()
        for attempt in range(3):
            try:
                with urlopen(Request(src['url'],headers={'User-Agent':'Mozilla/5.0'}),timeout=40) as f:
                    pdf=f.read(30000000)
                if hashlib.sha256(pdf).hexdigest()!=src['sha']:raise ValueError()
                break
            except Exception:
                if attempt==2:raise
        index.add(src['law'],src['sha'],extract(pdf))
        if not any(k[0]==src['law'] for k in index.text):raise ValueError()
        print('Indexed official source',src['law'],flush=True)
    while rows:
        results=[index.match(q) for q in rows]
        api.rpc('v84_save',dict(edition=edition,rows=results))
        rows=get(rows[-1]['id'])
    if get(0):raise ValueError()
if __name__=='__main__':
    try:run()
    except Exception as e:
        print('Evidence scan stopped',type(e).__name__,file=sys.stderr)
        sys.exit(1)

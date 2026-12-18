"""Offline book-specific pairing of raw OCR layers. No automatic approval."""
import re,json,hashlib,sys,collections,unicodedata
from pathlib import Path
from reconcile10 import parse,combine,norm,O,ANS,S,field_scores
from quality import EXAM
ROOT=Path(__file__).resolve().parent
def chapters(key,b):
    result=[]
    for i,chapter in enumerate(b['chapters']):
        start,title,*cat=chapter
        if not title:continue
        course=cat[0] if cat else b['category']
        if course=='Milletlerarası Kamu Hukuku':continue
        end=b['chapters'][i+1][0]-1 if i+1<len(b['chapters']) else b['pages']
        if key=='milletlerarasi':end=min(end,{157:183,186:199,204:205}[start])
        if key=='ticaret':end={130:157,249:313}.get(start,end)
        result.append((start,end,title,course))
    return result

def prepare(txt):
    # Preserve text and answer letters. Only isolate explicit boundaries.
    txt=txt.replace('\r','').replace('\x02','')
    txt=re.sub(r'(?im)^([|: .…_—\-]*)(?:ÇÖZÜM|COZUM|ÇÖZÜMÜ)\s*[:;.]\s*','Çözüm: ',txt)
    txt=re.sub(r"(?im)^(?:[|_—–\s]*)(?=(?:19|20)[0-9]{2}\s*[-–—]?\s*(?:KPSS|HMGS|Adli|İdari|Avukat|Mezun|Nisan|Kaymakam|Aralık|Mayıs|Sayıştay|Eylül))",'\n',txt)
    txt=re.sub(r'(?im)^(?:[| ]*)(\d{1,3})\s*[.]\s*\n\s*(?=[^\n])',r'\1. ',txt)
    txt=re.sub(r'(?m)^(\d{1,3}\.)\s*([A-ZÇĞİÖŞÜ])',r'\1 \2',txt)
    txt=re.sub(r'(?i)(?<!\w)CEVAP\s*[-—–:]\s*([A-E])(?=\s|$|[.,])',lambda m:'Cevap '+m[1].upper()+'.',txt)
    return txt

def fingerprint(row):
    return norm(row['stem'])+'|'+('|'.join(sorted(map(norm,row['choices']))))
def review(rows):
    seen=set()
    for x in rows:
        r=x.get('row')
        if not r:continue
        why=None
        if any(re.fullmatch(r'(?i)(yalnız|yalniz|sadece|ve|[.,—-]+)[.! ]*',z.strip()) for z in r['choices']):why='incomplete'
        if '?' in ' '.join(r['choices']) and any(len(c)>350 for c in r['choices']):why='boundary'
        if len(r['stem'])<190 and re.search('(?i)yukarıdaki olay|verilen bilgilere göre|yukarıdaki bilgi|bu olayda',r['stem']):why='shared_context'
        if re.search(r'(?im)çözüm[:.]|cevap\s*[A-E]\b',' '.join(r['choices'])):why='boundary'
        if fingerprint(r) in seen:why='duplicate'
        if why:
            x.pop('row');x['errors'].append(why)
        else:seen.add(fingerprint(r))
    return rows

def assemble(key,work,source,ref=None,partial=False):
    b=json.loads((ROOT/'books.json').read_text(encoding='utf8'))[key]
    if hashlib.sha256(source.read_bytes()).hexdigest()!=b['sha']:raise ValueError('edition mismatch')
    cache=next((work/key).iterdir())
    primary={int(f.stem):json.loads(f.read_text(encoding='utf8')) for f in cache.glob('[0-9]*.json')}
    secondary={int(p):s for p,s in json.loads(ref.read_text(encoding='utf8')).items()} if ref else {}
    output=[]; unmatched=[];counts=[]
    for lo,hi,title,course in chapters(key,b):
        ids=range(lo,hi+1)
        if not partial and any(p not in primary for p in ids):raise ValueError(('missing page',key,lo))
        m={p:primary[p]['meta'] for p in ids if p in primary}
        texts={p:prepare(primary[p]['text']) for p in m}
        alternative={p:prepare(secondary[p]) for p in ids if p in secondary}
        desc=dict(chapters=[[lo,title]],category=course,file=source.name)
        first,un=parse(texts,m,desc,'scan')
        second,other=parse(alternative,m,desc,'archive') if alternative else ({},[])
        if partial:
            for p in alternative:m.setdefault(p,{})
        merged=combine(first,second,m)
        for x in merged:
            x.update(topic=title,first=lo,limit=hi)
            if x.get('prose') and not x.get('table') and 'row' in x:
                # Only identical independent passes qualify for a side-by-side preview.
                k=(x['page'],x['number'])
                if first.get(k,{}).get('prose')==second.get(k,{}).get('prose') and len(x['prose'])<1200:
                    x['solution_preview']=x['prose']
            x.pop('prose',None)
            if x.get('answer') and x['errors']:x['flags'].append('check_key')
        counts.append((lo,len(first),len(second),len(merged),sum('row'in x for x in merged)))
        output+=merged
        unmatched+=un
    return review(output),unmatched,counts
if __name__=='__main__':
    key=sys.argv[1];work=Path('batch2')
    rows,other,stats=assemble(key,work,Path(key+'.pdf'),work/(key+'.json'),'--partial' in sys.argv)
    (work/(key+'.merged')).write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    (work/(key+'.other')).write_text(json.dumps(other,ensure_ascii=False),encoding='utf8')
    print(key,stats,len(other))
    print(collections.Counter(e for x in rows for e in x['errors']))
    for lo,*_ in stats:
        q=[x for x in rows if x['first']==lo]
        print(lo,[(r['page'],r['number']) for i,r in enumerate(q) if not i or r['number']!=q[i-1]['number']+1],[(x['page'],x['number']) for x in q[-2:]])

"""Offline reconciliation. Never uploads or publishes. Only combine whole records."""
import json, re, sys, unicodedata, hashlib, collections, difflib
from pathlib import Path
from quality import EXAM, ANS, INVALID, BONUS, clean
from belgex9 import TABLE
from statistics import mean

Q=re.compile(r'^[| ]*(\d{1,3})[.,)]\s*(.*)')
Y=re.compile(r'^[|\s!(\[\]»©.—-]{0,6}((?:19|20)\d{2})\s*(.*)')
S=re.compile(r'(?im)^[| .,:;-]*(?:[ÇC][öo]z[üu]m)\s*[:;.]')
O=re.compile(r'(?<!\w)(A|B|C|©|GC|Cc|CO|D|E)\s*\)')
MAYBE_ROMAN=re.compile(r'(?im)^\s*[IİılLi1|V]{1,6}[.) ]|\b(?:yalnız|öncül|yukarıdaki(?:lerden|ler))\b')
LEX=['Mahkemesi','Anayasası','Meclisi','Cumhurbaşkanı','Yargıtay','Danıştay','milletvekili','Sayıştay','Başsavcısı','Başkanlığı','Cumhuriyet','hâkimler','yönetmelik','kanunların','Başdenetçisi','hukukunun','Bakanlığı','hürriyetler','Yönetimi']
def norm(t):
    return re.sub(r'[\s’‘\'“”"—–-]+','',unicodedata.normalize('NFC',t).lower())
def plain(t):
    return clean(re.sub(r'(?<=\w)-\s*\n\s*(?=\w)','',t.replace('\x02','').replace('\xad','')))
def warn_legal(t):
    return [w for w in set(re.findall(r'[^\W\d_]{7,}',t)) if w.lower() not in [x.lower() for x in LEX] and
            any(len(w)==len(x) and sum(a!=b for a,b in zip(w.lower(),x.lower()))==1 for x in LEX)]
def preprocess(pages):
    lines=[]
    for p,txt in sorted(pages.items()):
        for line in txt.splitlines():
            s=line.strip()
            if not s or re.search('(?i)M[ÜU]ESS[İI]R.*SORU BANKASI|Hukuku\\s*/\\s*Metin AYDIN',s):continue
            if lines and re.fullmatch(r'\d{1,3}[.)]',lines[-1][1]) and lines[-1][0]==p and not Q.match(s):
                lines[-1]=(p,lines[-1][1]+' '+s)
            else:lines.append((p,s))
    return lines

def heads(lines):
    result=[]
    for i,(p,line) in enumerate(lines):
        n=Q.match(line)
        if not n or not 0<int(n[1])<500:continue
        header=None
        for j in range(i-1,max(i-5,-1),-1):
            b=lines[j][1]
            if S.search(b) or ANS.search(b) or Q.match(b) or O.search(b):break
            year=Y.match(b)
            if year:
                title=plain(' '.join([year[2]]+[s for _,s in lines[j+1:i]]))
                if EXAM.search(title):header=(j,int(year[1]),title)
                break
        near='\n'.join(s for _,s in lines[i:i+22])
        near=S.split(near,1)[0]
        if not header and i and Q.match(lines[i-1][1]) and not '?' in lines[i-1][1] and not O.search(lines[i-1][1]):continue
        if header or ('?' in near and re.search(r'(?<!\w)A\)',near) and not re.search(r'(?m)^\d{1,3}\. ',near[len(line):])):
            result.append((i,n,header))
    return result

def parse(pages,meta,book,label):
    lines=preprocess(pages); starts=heads(lines); result={}; extra=[]
    used=set()
    for k,(i,n,header) in enumerate(starts):
        p=lines[i][0]; no=int(n[1]); key=(p,no); failures=[]; notes=[]
        end=len(lines)
        if k+1<len(starts):
            ni,_,nh=starts[k+1];end=nh[0] if nh else ni
        section=[n[2]]+[s for _,s in lines[i+1:end]]
        raw='\n'.join(section)
        # Side exercises have their own answer. Never borrow it for an exam question.
        bonus=re.search(r'(?im)^[ |•—-]*(?:[ŞS]U\s*DA\s*SORULAB[İI]L[İI]R|SORU\s+\d+\s*[:;])',raw)
        if bonus and S.search(raw[:bonus.start()]):raw=raw[:bonus.start()]
        marks=list(S.finditer(raw))
        for m in marks:used.add(i+raw.count('\n',0,m.start()))
        body=raw[:marks[0].start()] if marks else raw
        tail=raw[marks[0].end():] if marks else ''
        if len(marks)>1:failures.append('multiple_solutions')
        if not marks:
            # An explicit key on its own line may follow E without a solution.
            direct=re.search(r'(?im)^\s*Cevap\s*[:.]?\s*[A-E]\b',raw)
            if direct:
                body=raw[:direct.start()];tail=raw[direct.start():]
                notes.append('no_solution')
            else:failures.append('boundary')
        tail=re.sub(r'(?i)\bcevap[ \t]*\n[ \t]*(?=[A-E][’\']?[dt][iı]r\b)','Cevap ',tail)
        answers=list(ANS.finditer(tail))
        if len(answers)!=1 or ANS.search(body) or INVALID.search(tail) or BONUS.search(tail):failures.append('answer')
        ans=answers[0] if len(answers)==1 else None
        stop=(marks[0].end() if marks else len(body))+ans.end() if ans else len(raw)
        ep=lines[min(i+raw.count('\n',0,stop),len(lines)-1)][0]
        if ep-p>6 or any(t not in pages for t in range(p,ep+1)):failures.append('gap')
        if not header:notes.append('exam')
        opts=list(O.finditer(body))
        letters=''.join('C' if m[1] in ('©','GC','Cc','CO') else m[1] for m in opts)
        if letters!='ABCDE':failures.append('choices')
        if any(m[1] not in 'ABCDE' for m in opts):notes.append('marker')
        prefix=body[:opts[0].start()] if opts else body
        stem=plain(re.sub(r'^[—–-]\s+','',prefix))
        choices=[plain(body[m.end():opts[j+1].start() if j+1<len(opts) else None]) for j,m in enumerate(opts)]
        if '?' not in stem or not 15<=len(stem)<=8000 or re.search(r'(?m)^\d+\.\s.*\?',prefix):failures.append('stem')
        if not all(choices) or len(set(choices))<5:failures.append('incomplete')
        if re.search(r'[\ufffd|¦]|^o(?:[A-ZÇĞİÖŞÜ]|\s)|(?<=\w)- +(?=[a-zçğıöşü])|[a-zğıöşü][A-ZĞİÖŞÜ][a-zğıöşü]',body):notes.append('text')
        if MAYBE_ROMAN.search(body):notes.append('roman')
        terms=warn_legal(body)
        if terms:notes.append('legal_spelling')
        if header and (not 1900<=header[1]<=2100 or not header[2]):failures.append('source')
        topic=next((t for first,t in reversed(book['chapters']) if first<=p),None)
        if not topic:failures.append('topic')
        if key in result:
            result[key]['errors'].append('duplicate_number')
            extra.append(dict(page=p,number=no,reason='duplicate_number'));continue
        sol=tail[:ans.start()] if ans else ''
        table=bool(TABLE.search(sol) or any(meta.get(t,{}).get('grid') or meta.get(t,{}).get('cuts') for t in range(p,ep+1)))
        obj=dict(page=p,last=ep,number=no,errors=failures,flags=notes,origin=label,terms=terms,
                 table=table,answer=ans[1].upper() if ans else None)
        result[key]=obj
        if failures:continue
        obj['row']=dict(category=book['category'],topic=topic,source=book['file'],stem=stem,choices=choices,
            correct=ord(ans[1].upper())-65,explanation='',active=False,exam_name=header[2] if header else '',exam_year=header[1] if header else None,
            source_page=p,question_type='exam')
        if not table and sol.strip() and not re.search(r'[|�]|(?:\d+\s+){3}',sol):
            obj['prose']=plain(sol)
    for i,(p,line) in enumerate(lines):
        if S.match(line) and i not in used:extra.append(dict(page=p,reason='unmatched_solution'))
    return result,extra

def field_scores(row,meta):
    # Only exact sequences are scored. Never attach a number to a different reading.
    words=meta.get('boxes',[])
    if not words:return [None]*6
    joined=''; scores=[]
    for x,y,w,h,c,s in words:
        t=norm(s)
        joined+=t;scores.extend([c]*len(t))
    out=[];off=0
    for field in [row['stem'],*row['choices']]:
        needle=norm(field)
        i=joined.find(needle,off)
        if not needle or i<0:out.append(None);continue
        out.append(round(mean(scores[i:i+len(needle)]),1))
        off=i+len(needle)
    return out

def combine(primary,secondary,meta):
    rows=[];seen={}
    for key in sorted(set(primary)|set(secondary)):
        a=primary.get(key);b=secondary.get(key)
        options=[x for x in [a,b] if x and not x['errors'] and 'row' in x]
        if not options:
            record=dict(a or b)
            record['errors']=sorted({e for x in (a,b) if x for e in x['errors']})
            record.pop('row',None);record.pop('prose',None)
            rows.append(record);continue
        item=options[0].copy()
        row=item['row'].copy()
        notes=list(item['flags'])
        if a and b and a['answer'] and b['answer'] and a['answer']!=b['answer']:
            item['errors']=['key_conflict'];item.pop('row',None);item.pop('prose',None)
            item['answer']=None
            rows.append(item);continue
        if len(options)==2:
            other=options[1]['row']
            if norm(row['stem'])==norm(other['stem']):
                if row['exam_year'] is None and other['exam_year']:
                    row.update(exam_year=other['exam_year'],exam_name=other['exam_name'])
                    notes.remove('exam');notes.append('header_from_layer')
                if row['exam_year'] and other['exam_year'] and row['exam_year']!=other['exam_year']:notes.append('year_conflict')
            if list(map(norm,[row['stem'],*row['choices']]))!=list(map(norm,[other['stem'],*other['choices']])):
                notes.append('reading_difference')
        else:notes.append('single_read')
        if any(x.get('table') for x in (a,b) if x):
            item.pop('prose',None);item['table']=True
        if item['origin']=='scan':
            item['scores']=field_scores(row,meta[key[0]])
            if any(c is not None and c<85 for c in item['scores']):notes.append('low_score')
        identity=norm(row['stem'])+'|'+('|'.join(sorted(map(norm,row['choices']))))
        if identity in seen:
            item['errors']=['duplicate'];item.pop('row',None);item.pop('prose',None)
        else:
            seen[identity]=key
            item['row']=row
        item['flags']=notes
        rows.append(item)
    return rows

def reconcile(folder,bookname,source,old=None):
    catalog=json.loads(Path(__file__).with_name('books.json').read_text(encoding='utf8'))
    book=catalog[bookname];book['file']=source.name
    if hashlib.sha256(source.read_bytes()).hexdigest()!=book['sha']:raise ValueError('Unverified edition')
    reads={int(f.stem):json.loads(f.read_text(encoding='utf8')) for f in folder.glob('[0-9]*.json')}
    pages={n:d['text'] for n,d in reads.items()}
    meta={n:d['meta'] for n,d in reads.items()}
    original,extra=parse(pages,meta,book,'scan')
    second={}
    if old:
        import pypdfium2 as pdf
        with pdf.PdfDocument(str(old)) as doc:
            if len(doc)!=book['pages']:raise ValueError('Pagination differs')
            texts={}
            for p in sorted(pages):
                page=doc[p-1];layer=page.get_textpage()
                try:texts[p]=layer.get_text_bounded().replace('\r','').replace('\x02','')
                finally:layer.close();page.close()
        second,_=parse(texts,meta,book,'layer')
    merged=combine(original,second,meta)
    return merged,extra,original,second

def save(out,merged,extra,original,second):
    out.mkdir(parents=True,exist_ok=True)
    counts={k:sum(not x['errors'] and 'row' in x for x in v) for k,v in [('scan',original.values()),('layer',second.values()),('combined',merged)]}
    for name,data in [('review',merged),('unmatched',extra),('candidates',[x['row'] for x in merged if 'row' in x]),('summary',counts)]:
        (out/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(counts,len(extra),len(merged))
if __name__=='__main__':
    folder,book,pdf,out,*old=sys.argv[1:]
    save(Path(out),*reconcile(Path(folder),book,Path(pdf),old[0] if old else None))

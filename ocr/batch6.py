"""Private, resumable PDF extraction. Does not connect to production."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import re
import tesserocr
from vision6 import pdfium, read_page
from preflight import parse_v5

HERE = Path(__file__).resolve().parent
BOOKS = json.loads((HERE/'books.json').read_text('utf8'))
MODEL = 'e0c3338dc17503dc7d335a507c9ae01b2b46cfd07561171e1e1ac55d85e8e438'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, obj):
    tmp = path.with_suffix('.tmp.'+str(os.getpid()))
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf8')
    tmp.replace(path)

def selection(spec, count):
    if not spec:
        return set(range(1, count+1))
    pages = set()
    for entry in spec.split(','):
        if not re.fullmatch(r'\d+(-\d+)?', entry):
            raise ValueError('Invalid page range')
        values = list(map(int, entry.split('-')))
        if not 1 <= values[0] <= values[-1] <= count:
            raise ValueError('Page outside book or reversed range')
        pages.update(range(values[0], values[-1]+1))
    return pages

def groups(info, pages):
    chapters = info['chapters']
    for i, chapter in enumerate(chapters):
        start, topic = chapter[:2]
        if topic is None:
            continue
        end = chapters[i+1][0] if i+1 < len(chapters) else info['pages']+1
        category = chapter[2] if len(chapter)>2 else info['category']
        block = []
        for p in sorted(pages.intersection(range(start,end))):
            if block and block[-1]+1 != p:
                yield block, category, topic
                block = []
            block.append(p)
        if block:
            yield block, category, topic

def compare(rows, previous):
    index = {}
    for row in previous:
        index.setdefault((row['book'],row['source_page'],row['number']),[]).append(row)
    def canon(v):
        if isinstance(v,list):
            return list(map(canon,v))
        if isinstance(v,str):
            return ' '.join(v.translate(str.maketrans("’–—","'--")).split())
        return v
    for row in rows:
        hits = index.get((row['book'],row['source_page'],row['number']),[])
        if len(hits)!=1:
            row['comparison']='ambiguous' if hits else 'unmatched'
            continue
        row['differences']=[k for k in ('stem','choices','correct','exam_name','exam_year')
                            if canon(row.get(k))!=canon(hits[0].get(k))]
        row['comparison']='conflict' if row['differences'] else 'agreement'

def parse_batch(texts, category, topic):
    # Retry only an unresolved question with a standalone printed answer
    # directly under E. The delimiter is parser input only, never source text.
    rows, reviews = parse_v5(texts, category, topic)
    if not any(r['reason']=='solution_missing' for r in reviews):
        return rows, reviews
    pattern = r"(?m)(^.*\bE\)[^\n]+)\n(?=Cevap [ABCDE]['’]d[ıiuü]r\. *$)"
    retry = {p:re.sub(pattern, r"\1\nÇözüm: __KEY_ONLY__ ", t) for p,t in texts.items()}
    recovered, _ = parse_v5(retry,category,topic)
    pending = []
    for r in reviews:
        hits = [q for q in recovered if q['source_page']==r['page'] and q['number']==r['number']]
        if (r['reason']=='solution_missing' and len(hits)==1 and hits[0]['explanation']=='__KEY_ONLY__' and
                retry[r['page']]!=texts[r['page']] and
                not any(q['source_page']==r['page'] and q['number']==r['number'] for q in rows)):
            q = hits[0]
            q['answer_only'] = True
            q['explanation'] = ''
            rows.append(q)
        else:
            pending.append(r)
    return rows,pending

def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--book',required=True,choices=BOOKS)
    for name in ('pdf','model-dir','out'):
        cli.add_argument('--'+name,required=True,type=Path)
    cli.add_argument('--pages')
    cli.add_argument('--compare',type=Path)
    cli.add_argument('--force-image',action='store_true')
    a = cli.parse_args()
    info = BOOKS[a.book]
    if a.out.resolve().is_relative_to(HERE.parent):
        cli.error('Use a private output directory outside the repository')
    if sha(a.pdf)!=info['sha'] or sha(a.model_dir/'tur.traineddata')!=MODEL:
        cli.error('Unexpected book edition or model')
    pages = selection(a.pages,info['pages'])
    tag = hashlib.sha256(str((info['sha'], MODEL, sha(HERE/'vision6.py'),
                              tesserocr.tesseract_version(),a.force_image)).encode()).hexdigest()
    cache = a.out/tag
    cache.mkdir(parents=True,exist_ok=True)
    rows, review, modes = [], [], {}
    reads = 0
    doc = pdfium.PdfDocument(str(a.pdf))
    try:
        with tesserocr.PyTessBaseAPI(path=str(a.model_dir.resolve()),lang='tur',psm=6,oem=1) as api:
            for block, category, topic in groups(info,pages):
                texts = {}
                for p in block:
                    f = cache/f'{p}.json'
                    if not f.exists():
                        api.ClearAdaptiveClassifier()
                        save(f,read_page(doc,p,api,a.force_image))
                        reads += 1
                    texts[p], modes[p] = json.loads(f.read_text('utf8'))
                good, bad = parse_batch(texts,category,topic)
                for row in good:
                    row.update(book=a.book,status='draft')
                rows.extend(good)
                review.extend(bad)
    finally:
        doc.close()
    if not modes:
        cli.error('No question chapters selected')
    if a.compare:
        compare(rows,json.loads(a.compare.read_text('utf-8-sig')))
        rows.sort(key=lambda r:r['comparison']=='agreement')
    result = dict(book=a.book,source_sha256=info['sha'],reader=tag,pages=modes,
                  drafts=rows,review=review)
    target = a.out/(a.book+'-'+hashlib.sha256(str(sorted(pages)).encode()).hexdigest()[:12]+'.json')
    save(target,result)
    print(target.name,'pages',len(modes),'new',reads,'drafts',len(rows),'review',len(review),
          'conflicts',sum(r.get('comparison')=='conflict' for r in rows))

if __name__=='__main__':
    main()

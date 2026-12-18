"""Build a private, offline review pack. Keep PDFs and generated files outside Git."""
from reconcile10 import *
import shutil

def make(scan,old,source,images,retries,bookname,out):
    root=Path(__file__).parent
    cat=json.loads((root/'books.json').read_text(encoding='utf8'))[bookname]
    start=cat['chapters'][0][0]
    stop=cat['chapters'][-1][0] if cat['chapters'][-1][1] is None else cat['pages']+1
    if any(not (scan/f'{n}.json').is_file() for n in range(start,stop)):raise ValueError('Scan not finished')
    merged,extra,original,second=reconcile(scan,bookname,source,old)
    meta={};texts={};retry={};reread={}
    for n in range(start,stop):
        data=json.loads((scan/f'{n}.json').read_text(encoding='utf8'))
        meta[n]=data['meta']
        lines=data['text'].splitlines()
        f=retries/f'{n}.json'
        if f.exists():
            rr=json.loads(f.read_text(encoding='utf8'))['items']
            for x in rr:
                j=x['line'];text=x['tesseract']
                if not text or not text.strip() or '\n' in text or lines[j]!=x['source']:continue
                if text!=lines[j] and len(list(O.finditer(text)))>len(list(O.finditer(lines[j]))) and not S.search(text) and not ANS.search(text):
                    retry.setdefault(n,[]).append(lines[j]+' → '+text)
                    lines[j]=text
        texts[n]='\n'.join(lines)
    alt,_=parse(texts,meta,dict(cat,file=source.name),'region')
    for i,item in enumerate(merged):
        p=item['page'];k=(p,item['number'])
        other=alt.get(k)
        if p in retry and 'choices' in item['errors'] and other and not other['errors'] and other.get('answer')==item.get('answer') and other.get('answer'):
            if all(not x or not x.get('answer') or x['answer']==other['answer'] for x in [original.get(k),second.get(k)]):
                other['flags'].append('region')
                merged[i]=other
    seen=set()
    for item in merged:
        p=item['page']
        if p in retry:item['retry']=retry[p]
        item['topic']=next((v for n,v in reversed(cat['chapters']) if n<=p),'')
        item.pop('prose',None)
        if 'row' in item:
            r=item['row']
            fingerprint=norm(r['stem'])+'|'+('|'.join(sorted(map(norm,r['choices']))))
            if fingerprint in seen:
                item.pop('row');item['errors'].append('duplicate')
            seen.add(fingerprint)
    for x in extra:
        if not any(m['page']<=x['page']<=m['last'] and m['errors'] for m in merged):
            merged.append(dict(page=x['page'],number=None,flags=[],errors=[x['reason']],table=True))
    merged.sort(key=lambda x:(x['page'],x['number'] or 0))
    save(out,merged,extra,original,second)
    packet=dict(first=start,limit=min(stop,cat['pages']),category=cat['category'],source=source.name,hash=hashlib.sha256(json.dumps(merged).encode()).hexdigest(),items=merged)
    (out/'records.js').write_text('const pack='+json.dumps(packet,ensure_ascii=False)+';',encoding='utf8')
    shutil.copyfile(root/'review10.html',out/'index.html')
    print('Issues',collections.Counter(e for m in merged for e in m['errors']))
    print('Flags',collections.Counter(e for m in merged for e in m['flags']))
    print('Retry',len(retry))
    print('Origin',collections.Counter(m['origin'] for m in merged if 'row' in m))
    print('Examples',[(m['page'],m['number'],m.get('answer'),m.get('errors')) for m in merged if m['page'] in (12,13,23,24,25,26)])
    (out/'sayfalar').mkdir(exist_ok=True)
    for n in range(start,min(stop,cat['pages'])+1):
        dest=out/'sayfalar'/f'{n}.jpg'
        if not dest.exists():
            if (images/dest.name).exists():shutil.copyfile(images/dest.name,dest)
            else:
                import pypdfium2 as pdfium
                with pdfium.PdfDocument(str(source)) as pdf:
                    page=pdf[n-1];image=page.render(scale=1040/page.get_width(),grayscale=True)
                    image.to_pil().save(dest,quality=79)
if __name__=='__main__':
    scan,old,source,images,retries,bookname,out=sys.argv[1:]
    make(*map(Path,[scan,old,source,images,retries]),bookname,Path(out))

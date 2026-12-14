"""Re-read only failed option lines. Preserve the source for the final reviewer."""
import os,sys,json,re,hashlib
from pathlib import Path
os.environ['OMP_THREAD_LIMIT']='1'
from pair10 import *
from regions10 import crops
import tesserocr,pypdfium2 as pdfium
def region(key,work,model):
    source=Path(key+'.pdf')
    cache=next((work/key).iterdir())
    meta={};text={};attempts={}
    b=json.loads((ROOT/'books.json').read_text(encoding='utf8'))[key]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==b['sha']
    rows=json.loads((work/(key+'.merged')).read_text(encoding='utf8'))
    tocheck={i for x in rows if 'choices' in x['errors'] or 'incomplete' in x['errors'] for i in range(x['page'],min(x['last'],x['page']+1)+1)}
    with pdfium.PdfDocument(str(source)) as doc,tesserocr.PyTessBaseAPI(path=str(model),lang='tur',psm=7,oem=1) as api:
        for p in sorted(tocheck):
            f=cache/f'{p}.json'
            if not f.exists():continue
            d=json.loads(f.read_text(encoding='utf8'))
            lines=d['text'].splitlines()
            page=doc[p-1]
            try:
                for i,old,rect,im in crops(page,d):
                    if not re.search(r'(?<!\w)[OG0©][) ]|[Iiİl|]{2}\b|(?:A\)|B\)).*D\)|[Yy]aln',old):continue
                    if len(list(O.finditer(old)))>=5:continue
                    api.SetImage(im);api.SetSourceResolution(d['meta']['dpi']*2)
                    new=api.GetUTF8Text().strip()
                    if not new or '\n' in new or old==new or ANS.search(new) or S.search(new):continue
                    attempts.setdefault(p,[]).append([old,new,api.MeanTextConf()])
                    if len(list(O.finditer(new)))>len(list(O.finditer(old))):
                        lines[i]=new
            finally:page.close()
            text[p]='\n'.join(lines)
    for lo,hi,title,course in chapters(key,b):
        parts={}
        for p in range(lo,hi+1):
            d=json.loads((cache/f'{p}.json').read_text(encoding='utf8'))
            parts[p]=prepare(text.get(p,d['text']));meta[p]=d['meta']
        alt,_=parse(parts,meta,dict(chapters=[[lo,title]],category=course,file=source.name),'region')
        for i,x in enumerate(rows):
            if x['first']!=lo:continue
            y=alt.get((x['page'],x['number']))
            if y and not y['errors'] and x.get('answer') and x['answer']==y['answer'] and set(x['errors']) in ({'choices','incomplete'},{'choices'},{'incomplete'}):
                y.pop('prose',None);y.update(topic=title,first=lo,limit=hi,table=x.get('table') or y['table'])
                y['flags'].append('region');rows[i]=y
            if x['page'] in attempts and x['errors']:
                rows[i]['retry']=[old+' → '+new for old,new,c in attempts[x['page']]]
    review(rows)
    (work/(key+'.after')).write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    print(key,len(rows),sum('row'in x for x in rows),len(attempts),flush=True)
if __name__=='__main__':region(sys.argv[1],Path('batch2'),Path('work'))

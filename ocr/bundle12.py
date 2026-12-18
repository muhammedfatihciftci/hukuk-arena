from pipeline12 import *
import zipfile
def build():
    groups=compile_all(BOOKS,True);state={}
    for k,items in groups.items():
        stats=write_book(k,items);state[k]=dict(title=next(x['row']['category'] for x in items if 'row' in x),summary=stats)
        print(k,stats['status'],stats['transitions'],flush=True)
    base=Path('result12')
    total=collections.Counter(x['audit']['status'] for a in groups.values() for x in a)
    before=collections.Counter(x['prior'] for a in groups.values() for x in a if x['audit']['status']=='candidate')
    assert sum(total.values())==1514
    print('total',total,before)
    s=(ROOT/'panel12.html').read_text(encoding='utf-8-sig').replace('<script>','<script>window.pack12='+json.dumps(state,ensure_ascii=False)+';</script><script>',1)
    (base/'index.html').write_text(s,encoding='utf8')
    atomic(base/'summary.json',dict(total=total,by_prior=before,books=state,calibration=measure()))
    for tag in ('JSON','Kontrol'):
        path=Path('Hukuk-Arena-12-'+tag+'.zip')
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
            for f in base.rglob('*'):
                if f.is_file() and (f.parent==base or f.relative_to(base).parts[0] in BOOKS) and (f.suffix=='.json' or (tag=='Kontrol' and f.suffix in {'.js','.png','.html'})):
                    archive.write(f,f.relative_to(base),compress_type=zipfile.ZIP_STORED if f.suffix=='.png' else zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            for k in BOOKS:
                assert len(json.loads(z.read(k+'/candidates.json')))==state[k]['summary']['status'].get('candidate',0)
                if tag=='Kontrol':
                    for x in groups[k]:assert k+'/sayfalar/'+str(x['page'])+'.png' in z.namelist()
        print(path,path.stat().st_size,flush=True)
if __name__=='__main__':build()

from rules12 import *
from pipeline12 import *
from rescue12 import recover
from verify11 import guard
def validate():
 summary=get('result12/summary.json');print(summary['total'],summary['by_prior'])
 totals=collections.Counter()
 previous=collections.Counter()
 for k in BOOKS:
    folder=Path('result12',k)
    rows=get(folder/'review.json');sel=get(folder/'candidates.json')
    old=records(k)
    assert len(rows)==len(old)
    assert sel==[x['row'] for x in rows if x['audit']['status']=='candidate']
    for x,b in zip(rows,old):
        assert x['page']==b['page'] and x['number']==b['number']
        if x.get('row'):
            assert x['row']['active']==False
            if 'row' in b:
                assert all(x['row'][s]==b['row'][s] for s in ['correct','choices','stem','source_page','category','topic'])
            assert not x['table'] or not x['row']['explanation']
        a=x['audit']
        if a['status']=='candidate':
            assert not a['issues'] and a['score']==100 and not guard(x['row'])
            assert all(len(set(a['evidence'][f]))>=2 for f in ['stem','A','B','C','D','E','answer'])
            assert answer_ok(x)
            assert x['row']['category']!='Milletlerarası Kamu Hukuku'
            assert x['row']['exam_name'] and x['row']['exam_year']
            previous[x['status11']]+=1
        totals[a['status']]+=1
    print(k,len(sel),collections.Counter(x['audit']['status'] for x in rows))
 assert sum(totals.values())==1514 and totals==summary['total']
 print('passed',previous)
if __name__=='__main__':validate()
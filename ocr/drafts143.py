"""Compare readings with private references. Keep all edits outside production."""
from report143 import *
def build():
    refs={}
    for p in [PREVIOUS/'reference120.json',PREVIOUS/'final_gold.json',PREVIOUS/'unseen_gold.json',DEST/'sample_gold.json',DEST/'hold_gold.json',OUT/'visual.json']:
        for i,g in read(p).items():
            k,page,n=g['uid'].split('-')
            if sha(f'result12/{k}/sayfalar/{page}.png')!=g['page_sha']:raise ValueError('Stale reference')
            for f in g['labels']:
                key=(i,f);item=(g['uid'],plain(g[f]),g['page_sha'])
                if key in refs and refs[key]!=item:raise ValueError('Conflicting references')
                refs[key]=item
    result=[]
    layout={a['id']:a for a in read(OUT/'layout.json')}
    if sha(ROOT/'layout143.py')!=read(OUT/'summary.json')['code']:raise ValueError('Stale layout')
    for r in read(OUT/'differences.json'):
        for d in r['changes']:
            ref=refs.get((str(r['id']),d['field']))
            if not ref or (r['uid'],plain(d['reading']))!=ref[:2]:continue
            o=layout[r['id']]
            if o['uid']!=r['uid'] or o['fields'][d['field']]!=d['reading']:raise ValueError('Reading changed')
            flags=list(r['risks'])
            stem=' '.join(v['text']for v in o['stem'])
            if re.search(r'(?i)güncel-?\s*len|uyarlan|değişen mevzuat',stem):flags.append('adapted_exclude')
            if re.search(r'\d',d['original']+d['reading']):flags.append('number_review')
            if not re.sub(r'\s','',d['original'])==re.sub(r'\s','',d['reading']):flags.append('character_review')
            result.append(dict(id=r['id'],uid=r['uid'],page_sha=ref[2],publish=False,review=flags,**d))
    save(OUT/'drafts.json',result)
    print(len(result),[(v['id'],v['field']) for v in result])
if __name__=='__main__':build()

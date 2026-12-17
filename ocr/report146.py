"""Review-only exports. Preserve uncertain printed text and prior evidence."""
from local146 import *
from html import escape
import csv
def build():
    db,queue=inputs()
    rows=read(BASE/'context.json')
    labelled=read(BASE/'observations.json')
    notes={(v['id'],v['field']):v for v in labelled}
    if len(notes)!=len(labelled):raise ValueError('Duplicate observation')
    seen=set();remaining=[];verified=[];counts=Counter();entries=[]
    for a in rows:
        i=a['id'];f=a['field'];key=i,f
        if key in seen or a['publish']:raise ValueError('Duplicate or released')
        seen.add(key)
        q=db[i]
        if q['uid']!=a['uid'] or a['record']!=(q['stem'] if f=='stem' else q['choices'][F.index(f)-1]):raise ValueError('Stale record')
        pics=a['images'] or [a['context']]
        for name in pics:
            if name!=Path(name).name or not (CACHE/name).is_file():raise ValueError('Bad image')
        state='Bekliyor';reading=''
        if key in notes:
            v=notes[key]
            if v['publish'] or v['uid']!=a['uid'] or v['original']!=a['record'] or v['evidence']!=pics or a['manual'] or a['stage']!='review':raise ValueError('Mismatched evidence')
            reading=v['source']
            state='Eşleşti' if plain(reading)==plain(a['record']) else 'Fark'
            if key in {(6221,'E'),(6301,'D'),(6322,'E')}:state='Baskı incelemesi'
            if state=='Fark':verified.append(v)
        elif a['manual']:
            state='Önceki kontrol · '+{'match':'eşleşti','different':'fark','uncertain':'belirsiz'}[a['manual']]
        else:remaining.append(a)
        counts[state]+=1
        imgs=''.join('<img loading="lazy" src="local/'+escape(name)+'" alt="Sayfa görüntüsü">'for name in pics)
        entries.append((state,i,f,f'<article><h3>{i} · {f} &nbsp; {escape(a["uid"])} · {escape(a["stage"])}</h3><p>Kayda giren metin</p>{escape(a["record"])}<p>Kaynak görüntüsü</p>{imgs}'+('<p>Görsel okuma</p>'+escape(reading) if reading else '')+'</article>'))
    if not notes.keys()<=seen or seen!={(x['id'],x['field'])for x in queue}:raise ValueError('Incomplete')
    save(BASE/'differences.json',verified);save(BASE/'remaining.json',remaining)
    summary=dict(counts=dict(counts),questions=len({i for i,f in notes}),differences=len(verified),changed_questions=len({v['id']for v in verified}),remaining_scope=dict(Counter(v['stage']for v in remaining)))
    save(BASE/'summary.json',summary);print(summary)
    blocks=['<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Hukuk Arena 14.6</title><style>body{max-width:960px;margin:3vh auto;padding:12px;background:#eef2f6;color:#172c44;font:17px/1.55 system-ui}article{padding:18px;background:white;border-radius:10px;margin:14px 0}img{display:block;max-width:100%}p{font-size:.85em;color:#526579;margin-bottom:3px}summary{cursor:pointer;background:#143b4b;color:white;padding:12px;margin:6px 0}</style><h1>Görsel karşılaştırma · 14.6</h1>Kaynak sayfa numarası PDF sırasını gösterir. Tüm kayıtlar inceleme amaçlıdır. Yayın yapılmaz.']
    for status in sorted(counts):
        blocks.append('<details><summary>'+escape(status)+' · '+str(counts[status])+'</summary>')
        blocks.extend(body for state,i,f,body in sorted(entries) if state==status)
        blocks.append('</details>')
    (BASE/'inceleme.html').write_text(''.join(blocks)+'</html>',encoding='utf8')
if __name__=='__main__':build()

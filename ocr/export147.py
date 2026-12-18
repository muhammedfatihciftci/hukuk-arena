from repair147 import *
from html import escape
from difflib import SequenceMatcher
log=read(DEST/'patches.json')
byid={q['id']:q for q in read(DEST/'drafts.json')}
def mark(a,b):
 s=''
 for op,i,j,_,_ in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
  if op=='insert':continue
  x=escape(a[i:j])
  s+=x if op=='equal' else '<mark>'+x.replace(' ','·')+'</mark>'
 return s
blocks=['''<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Hukuk Arena 14.7</title><style>body{margin:4vw auto;padding:0 18px;max-width:980px;background:#f0f3f5;color:#12354a;font:17px/1.5 system-ui}article{background:white;border:1px solid #d1dbe0;border-radius:10px;margin-bottom:20px;padding:18px}h2{font-size:19px;margin:0}small{color:#486477}section{display:grid;grid-template-columns:1fr 1fr;gap:12px}div{padding:12px;background:#f7f8fa;border-radius:7px}mark{background:#ffd3c7}div+div mark{background:#abefd8}h3{font-size:14px;margin-bottom:6px}b{display:block;font-size:13px;margin-bottom:8px} @media(max-width:600px){section{display:block}}</style><h1>Hukuk Arena · 14.7</h1><p>{len(log)} soru · {sum(len(a['changes'])for a in log)} değişiklik · Yalnızca inceleme</p><p>Renkli noktalar değişen boşlukları gösterir. Cevap ve mevzuat denetimi bekleniyor.</p>''']
blocks[0]=blocks[0].replace("{len(log)}",str(len(log))).replace("{sum(len(a['changes'])for a in log)}",str(sum(len(a['changes'])for a in log)))
for r in log:
 d=byid[r['id']]
 blocks.append(f"<article><h2>{r['id']} · {escape(d['category'])}</h2><small>{escape(d['title'])} · PDF {d['p']}</small>")
 if d['held_fields']:blocks.append('<p>Ek inceleme gereken alanlar '+', '.join(d['held_fields']).replace('stem','Kök')+'</p>')
 for x in r['changes']:
  a,b=x['old'],x['new'];label='Soru kökü' if x['field']=='stem' else x['field']+' şıkkı'
  blocks.append(f'<h3>{label}</h3><section><div><b>Önceki kayıt</b>{mark(a,b)}</div><div><b>Onarım taslağı</b>{mark(b,a)}</div></section>')
 blocks.append('</article>')
(DEST/'karsilastirma.html').write_text(''.join(blocks)+'</html>',encoding='utf8')
done={key(p)for a in log for p in a['changes']}|{key(v)for v in read(DEST/'visual.json')}
remain=read(BASE/'remaining.json')
left=[x for x in remain if key(x)not in done]
write('remaining.json',left)
priority=[]
for a in log:
 q=byid[a['id']]
 for x in a['changes']:
  if x['field']!='stem' and F.index(x['field'])-1==q['correct']:
   priority.append(dict(id=q['id'],uid=q['uid'],field=x['field'],old=x['old'],new=x['new'],publish=False,requires='answer_and_law'))
write('answer_review.json',priority)
print(len(priority),len(left))

"""Build private offline review UI and inactive JSON. Run after verify11."""
from verify11 import *
import zipfile
base=Path('result11')
allrows=[]; index=[];images=[]
titles={'anayasa':'Anayasa Hukuku','is':'İş Hukuku','ticaret':'Ticaret Hukuku','milletlerarasi':'Milletlerarası Özel Hukuk'}
for k in BOOKS:
 folder=base/k
 source=Path('out10' if k=='anayasa' else 'OcrGrup2/'+k)
 rows=get(folder/'review.json')
 allrows+=rows
 candidates=get(folder/'candidates.json')
 assert candidates==[x['row'] for x in rows if x['audit']['status']=='candidate']
 assert all(not r['active'] and not guard(r) for r in candidates)
 assert all(not x.get('table') or not x.get('row',{}).get('explanation') for x in rows)
 used=set()
 for x in rows:
    for j in range(max(x.get('first',8),x['page']-1),min(x.get('limit',474),max(x['page']+1,x['last']))+1):
        used.add(j)
 ext='jpg' if k=='anayasa' and not Path('Anayasa-10-Kontrol.zip').exists() else 'png'
 for n in sorted(used):
    f=source/'sayfalar'/f'{n}.{ext}'
    if not f.exists() and not (ext=='png' and k=='anayasa'):raise ValueError((k,n))
    images.append((f,k+'/sayfalar/'+f.name))
 cat=titles[k]
 pack=dict(category=cat,source=k+'.pdf',hash=hashlib.sha256((folder/'review.json').read_bytes()).hexdigest(),items=rows)
 (folder/'index.html').write_text((ROOT/'review11.html').read_text(encoding='utf-8-sig').replace('KITAPADI',cat).replace('.png','.'+ext),encoding='utf8')
 (folder/'records.js').write_text('const pack='+json.dumps(pack,ensure_ascii=False)+';',encoding='utf8')
 stats=get(folder/'summary.json');s=Counter(stats['statuses'])
 print(k,s,stats['prior'],stats['changes'])
 index.append(f'<a href="{k}/index.html"><b>{cat}</b><strong>{len(candidates)} / {len(rows)}</strong><span>OCR kontrolünü geçen</span><p>{s["review"]} inceleme · {s["metadata"]} sınav bilgisi eksik · {s["incomplete"]} eksik soru</p></a>')
stats={k:get(base/k/'summary.json') for k in BOOKS}
total=Counter(x['audit']['status'] for x in allrows)
prior={k:Counter(x['audit']['status'] for x in allrows if x['prior']==k) for k in ['flagged','clean','metadata','incomplete']}
print(total,prior,flush=True)
(base/'summary.json').write_text(json.dumps(dict(version='11.0',books=stats,total=total,prior=prior,active=0),ensure_ascii=False,indent=2),encoding='utf8')
(base/'index.html').write_text(f"""<!doctype html><html lang=tr><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Hukuk Arena · Kaynak denetimi</title>
<style>body{{background:#f4f5f1;color:#142f40;max-width:920px;margin:5vh auto;padding:0 5%;font:16px/1.5 system-ui}}small,strong{{color:#00665c}}small{{font-weight:750;letter-spacing:2px}}h1{{font:600 38px Georgia}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:14px}}a{{padding:22px;background:white;color:inherit;text-decoration:none;border-radius:10px;border:1px solid #dde3e4}}a:hover{{border-color:teal}}b,strong{{display:block;font-size:20px}}strong{{font-size:30px;margin-top:12px}}a p{{font-size:14px;color:#384c58;margin-bottom:0}}</style>
<small>HUKUK ARENA &nbsp; / &nbsp; PDF ENGINE 11.0</small><h1>Kaynak denetimi</h1>
<p>{len(allrows)} kayıt arasından <b style="display:inline">{total['candidate']}</b> soru OCR kontrolünü geçti. Önceki uyarılı gruptan {prior['flagged']['candidate']} soru bu sayıya dahil. Tüm kayıtlar pasif.</p>
<section>{''.join(index)}</section><h2>Kontrol sırası</h2><p>Dersi açın ve listeden bir filtre seçin. Her soruda kanıtları genişletip okunan cevabı ve eksik eşleşmeleri kaynak sayfayla karşılaştırın. Tablo şüphesi olan çözümler boş bırakılır. Her dersin kontrol edilen kayıtlarını ayrı indirin.</p>
<p>OCR kontrolü hukuki güncellik veya yayın onayı sağlamaz. Ticaret kitabındaki 557 sayısına karşılık bölüm numaraları 558 kayıt veriyor. İş Hukuku PDF sayfa 153’te 205 numarası tekrarlanıyor.</p></html>""",encoding='utf8')
for name in ['Hukuk-Arena-11-JSON.zip','Hukuk-Arena-11-Kontrol.zip']:
 with zipfile.ZipFile(name,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
    for f in base.rglob('*'):
        if f.is_file() and (f.suffix=='.json' or ('Kontrol' in name and f.suffix in ('.js','.html'))):z.write(f,f.relative_to(base))
    if 'Kontrol' in name:
        for f,arc in images:
            if f.exists():z.write(f,arc,compress_type=zipfile.ZIP_STORED)
        if Path('Anayasa-10-Kontrol.zip').exists():
            with zipfile.ZipFile('Anayasa-10-Kontrol.zip') as prev:
                for f,arc in images:
                    if not f.exists():z.writestr(arc,prev.read('sayfalar/'+f.name),compress_type=zipfile.ZIP_STORED)
 with zipfile.ZipFile(name) as z:assert z.testzip() is None
 print(name,Path(name).stat().st_size,flush=True)

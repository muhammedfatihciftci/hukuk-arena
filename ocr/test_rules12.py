from rules12 import *
a='aşağıdakiifadelerden';b='aşağıdaki ifadelerden'
assert spacing(a,{'a':b,'b':b})==b and spacing(a,{'a':b})==a
assert spacing(a,{'a':'aşağıdaki hükümler','b':'aşağıdaki hükümler'})==a
assert tr('İŞ IĞDIR')=='iş ığdır' and canon('temel hak-\nlar')=='temel haklar'
print("12.5 passed",flush=True)
assert all(known(s) for s in ['Yönetici','Anayasayı','Meclise','Hâkimler','Mahkemesi','İşverenin','Kanunu’na','Müteselsil','İstinaf'])
assert not known('Hakimlerr') and not known('Kanvrı')
print("12.6 passed",flush=True)
for a,b in [('doğrudur','yanlıştır'),('yapılabilir','yapılamaz'),('en az','en fazla'),('3 ay','3 yıl'),('15 gün','5 gün'),('2/3','3/2'),('4857','4851'),('değildir','doğrudur'),('%10','10')]:
 assert conflict(a,[b]),(a,b)
assert not conflict('3 ay',['3 ay'])
print("12.7 passed",flush=True)
q='A) 1 B) 2\nC) 3 D) 4\nE) 5'
assert options(q)==list('12345')
assert options(q.replace('C)','©)')) is None and options(q.replace('C)','©)'),['ABCDE'])==list('12345')
assert options(q.replace('5','3')) is None and options(q.replace('B)','D)')) is None
assert options(q+' Çözüm: ek') is None and options(q.replace('1','İki\nsatır'))[0]=='İki satır'
print("12.8 passed",flush=True)
s='I- Bir II- İki III- Üç hangisi?';ch=['Yalnız I','Yalnız II','I ve II','II ve III','I, II ve III']
assert roman_ok(s,ch) and not roman_ok(s.replace('II- İki',''),ch)
assert not roman_ok(s,ch+['IV']) and not roman_ok(s,ch+['Yalnız Il'])
assert roman_ok('Kaç kişi?',list('12345'))
print("12.9 passed",flush=True)
assert source_answer("Cevap B'dir.\nŞU DA SORULABİLİR\nCevap A'dır.")=='B'
assert source_answer("Cevap B'dir. Cevap C'dir.") is None
assert source_answer("Soru iptal edildi. Cevap A'dır.") is None
assert source_answer("Cevap C'dir.",'D') is None
for r in get('lab12/refs.json'):
 x=next(x for x in records(r['k']) if x['page']==r['p'] and x['number']==r['n'])
 assert x['answer']==r['ref'][-1]
print("12.10 passed",flush=True)
assert not solution({'table':True},['A B'],'A B')
assert not solution({},['Tablo 1'],'Tablo 1')
assert solution({},['İlk sayfa','ikinci sayfa.'],'İlk sayfa ikinci sayfa.')=='İlk sayfa ikinci sayfa.'
assert not solution({},['İlk sayfa','ikinci sayfa.'],'ilk sayfa eksik')
assert not solution({'row':{}})
print("12.11 passed",flush=True)
exams=[exam_record(k,x) for k in BOOKS for x in records(k) if x['audit']['status']=='metadata']
assert len(exams)==183 and sum(bool(t) for t in exams)>0
print('Recovered',sum(bool(t) for t in exams))
print("12.12 passed",flush=True)
d=dict(stem='Hangisi doğrudur? Soruda verilen bilgilere göre en az kaç gün olmalıdır?',choices=['Bir gün','İki gün','Üç gün','Dört gün','Beş gün'],correct=0)
tests=duplicates([('a',d),('b',dict(d,choices=d['choices'][::-1],correct=4)),('c',dict(d,correct=1)),('d',dict(d,stem=d['stem'].replace('az','çok')))])
assert ('b','duplicate') in tests['a'] and ('c','key_conflict') in tests['a'] and ('d','similar') in tests['a']
print('Pairs',len(duplicates([(uid(k,x),x['row']) for k in BOOKS for x in records(k) if x.get('row')])) )
print("12.13 passed",flush=True)
assert vision_dispute('3 ay',['3 yıl'])=='critical_check'
assert vision_dispute('Kıdem',['Kıdem'])=='supported'
v=vision_pilot();print('Vision',v);assert sum(v.values())==48
print("12.14 passed",flush=True)
m=measure();print(m)
for v in m.values():assert v['passed'] and v['wrong_key']==0 and v['exact']==v['fields']
x=next(x for x in records('is') if x['audit']['status']=='candidate')
x['audit']['issues'].append('key_conflict')
assert evaluate('is',x)['audit']['status']=='review'
print("12.15 passed",flush=True)

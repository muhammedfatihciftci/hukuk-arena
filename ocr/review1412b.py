"""Offline follow-up to the original 14.12 archive. No writes to server."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json, zipfile, re, sys, datetime

ABC='ABCDE'
FIX={5824:{0:'1 ay'},6058:{0:'5 gün',2:'10 gün'},6062:{4:'1 ay'},6072:{2:'1 ay'},
     6200:{3:'1 ay'},6221:{3:'1 ay',4:'3 ay'},6297:{3:'1 yıl'},6298:{2:'1 ay'},
     6301:{2:'1 ay',3:'3 ay',4:'6 ay'},6302:{2:'1 ay'},6332:{3:'1 yıl'},
     6356:{2:'1 ay'},6359:{3:'1 ay'}}
HOLD={5388,5423,5879,6072,6085,6128,6271}
MULTI={5573: [True,False,False,True,False],5587:[False,False,True,True,None],6188:[True,True,None,False,False]}
CHANGE={5497,5573,5587,6188,6077,6104,5369,5802,5511}
TEXT={5442,5444,5445,5464,5879,6114,6203,6312,6345,6354,6356}
# First full year of conservative comparison, not an enactment date.
SINCE={2002:[5358,5368,5425,5428,6295,6312],2003:[6100,6105],
       2011:[5361,5958,5377,6114,5948],
       2019:[5356,5363,5367,5442,5444,5445,5447,5450,5452,5460,5532,5534,5962,6202,6219,6319,5824],
       1996:[5355,5357,5359,5360,5364,5366,5370,5415,5467,5468,5469,5549,5814,5815,5905,5954,6057,6058,6181,6183,6297,6332,6354,6358]}
URL={'2709':'https://www.anayasa.gov.tr/tr/mevzuat/anayasa',
     '6216':'https://www.anayasa.gov.tr/tr/mevzuat/kanun/'}


def check(ok,item):
    if not ok:
        raise ValueError(item)


def verify(raw,pin):
    check(sha256(raw).hexdigest()==pin,'input changed')
    return raw


def match(q,cal):
    name=q['exam'].lower().replace('i̇','i').replace('â','a')
    if re.search(r'\b(?:19|20)\d{2}\b',name):
        return 'MULTIPLE',None
    tag=None
    if "ön sınav" in name or "i̇yös" in name:tag="I"
    elif 'kaymakam' in name: tag='K'
    elif 'sayıştay' in name and 'yazılı' not in name: tag='S'
    elif 'kpss' in name: tag='PH' if 'hukuk' in name else 'PK' if 'kamu yönetimi' in name and q['year']==2017 else 'P'
    elif 'mesleklerine giriş' in name:
        tag='HN' if 'nisan' in name else 'HE' if 'eylül' in name else None
    elif 'adli' in name or 'idari' in name:
        tag=next((v for s,v in [('nisan','JN'),('mart','JM'),('haziran','JH'),
                 ('aralık','JD'),('ekim','JA')] if s in name),'J')
        if q['year']==2014 and 'idari' in name and 'adli' not in name:tag='JI'
        if tag=='JA' and 'avukat' not in name:return 'UNKNOWN',None
        if tag=='JD' and q['year']>=2020:tag='J'
    if tag=="JH" and "idari" in name:return "UNKNOWN",None
    if tag=="PH" and q["year"] in (2018,2019):tag="PH_ONLY"
    rows=[v for v in cal if int(v[1][:4])==q['year'] and
          (v[0]==tag or (tag=="PH_ONLY" and v[0]=="PH") or (tag=='PH' and v[0]=='P'))]
    if len(rows)!=1:return 'UNKNOWN',None
    _,a,b,url=rows[0]
    return ('DAY' if a==b else 'WINDOW'),[a,b,url]


def run(root):
    archive=root/'input/Hukuk-Arena-14.12-Denetim.zip'
    verify(archive.read_bytes(),'8601b0dc1db1cdde6a02c2f0b9515deca4e79d33a18d97cb462825a6d4530b92')
    verify(b''.join(p.read_bytes() for p in sorted((root/'proof').glob('*.png'))),
           '8c19eb0371846a6d0cdcbff45192fae90a75126cb0db1ce76e2b305cad0d6abd')
    with zipfile.ZipFile(archive) as z:
        bank=json.loads(z.read('input/questions.json'))
        rules=z.read('input/rules.txt').decode('utf8')
        registry={x['law_no'] for x in json.loads(z.read('input/sources.json'))}
        previous={x['id']:x for x in json.loads(z.read('result/manual_review.json'))}
    cal=json.loads(verify((root/'input/calendar.json').read_bytes(),
            '14df11e0f2d39b60c8a35d583487f147d7dc421463c417ef883a81b2e52f9da0'))
    rules+='\n'+verify((root/'input/additions.txt').read_bytes(),
            'ecbf498e1321ce32e2b2892e6b897753368da06691510db1e2e1555fee7737bf').decode('utf8')
    table={}
    for line in rules.strip().splitlines():
        if not line:continue
        ids,law,refs,expected,why=line.split('|')
        for i in map(int,ids.split()):
            check(i not in table,i)
            table[i]=(law,refs.split(','),expected,why)
    sources=sorted((root/'input').glob('official*.json'))
    verify(b''.join(f.read_bytes() for f in sources),'93ae1dd0c2f813ae922911189d2183d41110ab4d0b919fc371acbb73c61162ce')
    originals={x['id']:x for f in sources for x in json.loads(f.read_bytes())}
    cases={
        5394:('10/1','D','Eşitlik ilkesi Genel Esaslar bölümünde.'),
        5422:('51/1,51/5','C','Kamu görevlileri için mutlak yasak yok. Diğer şıklar üyelik ve izin serbestisine uygun.'),
        5497:('116/4',None,'Eski seçim anı ile güncel göreve başlama anı farklı. Güncel eşiği veren şık yok.'),
        5498:('83/2','B','Ağır cezalık suç ve suçüstü birlikte yalnız B içinde. Salt isnat veya hafif suç yetmez.'),
        5501:('96/1','A','A toplantı oranı, salt çoğunluk ve asgari sınırı birlikte sağlıyor. D taban sınırı atlıyor.'),
        5503:('85/1','E','AYM, yedi gün ve tek milletvekilinin başvurabilmesi birlikte yalnız E içinde.'),
        5504:('84/1,84/2,84/4,106/4,84/3','E','İstifa, kesin hüküm ve devamsızlık usulleri farklı. D atamada oylama öngörüyor. E komisyon raporu ve gizli oyu içeriyor.'),
        5805:('26/1,29/1,33/1,34/1,68/3','A','Yayım araçları için izin sistemi istisnası var. Diğer seçeneklerde ön izin aranmaz.'),
        5908:('70/1,73/1,67/1,49/1,74/1','D','Çalışma hem hak hem ödev olarak tanımlanmıştır.'),
        6194:('93/1','A','Kendiliğinden toplantı ekim ayının ilk günüdür. Diğer tarihler ve davet şartı uyuşmaz.'),
        6314:('68/5,68/6','B','Memurlar, hâkim ve savcılar ile askerler kapsamdadır. ÖSYM 8. soruda C şıkkı II, III ve V içerir. Mevcut C tekrarlı, kaynak farkı açık.')}
    for i,(arts,ans,why) in cases.items():
        q=next(q for q in bank if q['id']==i)
        table[i]=('2709',arts.split(','),q['choices'][ABC.index(ans)] if ans else None,why)
    inputs=sorted((root/'input').glob('phrases*.json'))
    verify(b''.join(p.read_bytes() for p in inputs),'1e1e90a52514d05d5d0a2fc846fb84813d2eaf2933838ecc07731dbec7e4243a')
    hints=[dict(id=i,field='-ABCDE'[j],ref=ref,start=start,length=n,total=total,
                status='SEARCH_ONLY') for f in inputs for i,j,ref,start,n,total in json.loads(f.read_bytes())]
    rows=[];patch=[];slots=[];impact={}
    for q in bank:
        i=q['id'];opts=q['choices'][:]
        check(len(opts)==5 and not q['publish_ready'],i)
        for index,val in FIX.get(i,{}).items():
            patch.append(dict(id=i,option=ABC[index],before=opts[index],after=val,
                              uid=q['uid'],proof=f'proof/{i}.png',publish_ready=False))
            opts[index]=val
        law,refs,target,note=table.get(i,('',[],None,''))
        if i==6271 or i in MULTI:target=None
        date_scope,calendar=match(q,cal)
        since=next((y for y,ids in SINCE.items() if i in ids),None)
        if i in (5463,5464,6060) and calendar and calendar[0]>'20180709':since=2018
        stable=bool(since and q['year']>=since and date_scope in ('DAY','WINDOW'))
        if i in (5394,5498,5501,5503,6194) and calendar:stable=True
        if i in {5568,5569,5988,6208,6365,6298,6302,6047,6048,6049,6345} and calendar and q['year']>=2013:
            stable=True
        old={6104:'25',6077:'100.000'}.get(i,target if stable else None)
        issues=[]
        original=originals.get(i)
        if original:
            original['book_key']=key0=ABC[q['correct']]
            original['different_key']=bool(original['official_key'] and original['official_key']!=key0)
            if original['match'] not in ('NORMALIZED','PAGE_BREAK'):issues.append('ORIGINAL_DIFFERENCE')
            if i==5369:
                calendar=['20110116','20110116',original['source']]
                date_scope='DAY'
        if not law:issues.append('NO_RULE')
        if i in CHANGE:issues.append('CHANGED')
        if i in HOLD:issues.append('DISPUTED')
        if q['text_open'] or i in TEXT:issues.append('TEXT')
        if i in FIX or i==5368:issues.append('NEW_DRAFT')
        if law and law not in registry:issues.append('EXTERNAL_LAW')
        if not calendar:issues.append(date_scope)
        if not stable:issues.append('HISTORY')
        key=ABC[q['correct']]
        version=sha256(json.dumps([i,q['uid'],q['stem'],opts,key,q['year'],q['exam']],
                                     ensure_ascii=False).encode()).hexdigest()
        verdicts=[]
        for j,v in enumerate(opts):
            def decide(value):
                return None if i in HOLD or value is None else v==value
            current=decide(target)
            historical=decide(old)
            if i in MULTI:
                current=MULTI[i][j]
                if i in (5573,6188):historical=(j==(0 if i==5573 else 1))
            verdicts.append(current)
            links=refs[j:j+1] if len(refs)==5 else refs[:]
            if i==5958 and j==4:links.append('74/4')
            for ref in links:
                impact.setdefault(law+':'+ref.split('/')[0],set()).add(i)
            slots.append(dict(id=i,version=version,choice=ABC[j],text=v,law=law,refs=links,
                              current_match=current,exam_match=historical,basis=note,
                              url=URL.get(law,'https://www.mevzuat.gov.tr/MevzuatMetin/1.5.'+law+'.pdf' if law else None)))
        single=verdicts.count(True)==1 and None not in verdicts
        if not single or not verdicts[q['correct']]:issues.append('UNVERIFIED_KEY')
        comparison=('DEGISMIS' if i in CHANGE else 'TARTISMALI' if i in HOLD else
                    'MULGA' if i==5948 else 'GUNCEL' if stable else None)
        rows.append(dict(id=i,uid=q['uid'],version=version,prior_version=previous[i]['version'],
                    category=q['category'],exam=q['exam'],year=q['year'],book=key,law=law,
                    calendar=calendar,date_scope=date_scope,comparison=comparison,
                    current=target if i not in HOLD else None,exam_value=old,
                    matches=[ABC[k] for k,x in enumerate(verdicts) if x],single=single,issues=issues,rule=note,source_type='cikmis',original=original,
                    status='NEEDS_MANUAL_REVIEW',publish_ready=False))
    check(len(rows)==len(set(x['id'] for x in rows))==861 and len(slots)==4305,'scope')
    return dict(original_checks=list(originals.values()),search_only=hints,manual_review=rows,options=slots,patches=patch,
                impact={k:sorted(v) for k,v in impact.items()},
                priority=[r for r in rows if not r['issues']],
                unresolved=[r for r in rows if not r['law']])


if __name__=='__main__':
    root=Path(sys.argv[1])
    out=root/'result'
    out.mkdir(exist_ok=True)
    for name,data in run(root).items():
        (out/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
        print(name,len(data))

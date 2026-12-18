"""Second-stage review. Keep the first run and source texts unchanged."""
import re,os,subprocess,shutil
from engine142 import *
from audit141 import accuracy
from difflib import SequenceMatcher

def local_morphology(tokens):
    # Optional offline Zemberek classpath. Only words, no sentences or documents.
    cp=os.environ.get('ZEMBEREK_CLASSPATH')
    if not cp:return None
    runner=os.environ.get('JJS') or shutil.which('jjs')
    if not runner:raise RuntimeError('Local Java 8 jjs required')
    words=sorted(set(tokens))
    if not words:return set()
    p=subprocess.run([runner,'-cp',cp,str(ROOT/'morphology142.js')],input='\n'.join(words)+'\n',
        capture_output=True,text=True,encoding='utf-8',check=True,timeout=240)
    lines=[s.split('\t') for s in p.stdout.splitlines() if s.startswith('TR142\t')]
    if len(lines)!=len(words) or any(len(a)!=3 or a[1]!=w or a[2] not in ('0','1') for a,w in zip(lines,words)):
        raise RuntimeError('Incomplete morphology response')
    return {w for _,w,ok in lines if ok=='1'}

def checks(s,field,variants):
    t=plain(s);v=low(t);reasons=set()
    if re.search(r'\b(?:9[6oO]|[oO]o)\s+\d{1,3}\b|\d(?:TL|USD|EUR)\b|\bTL(?:lik|lık|ye|yi)\b',t):reasons.add('number_or_currency')
    if re.search(r'\b\d+[A-ZÇĞİÖŞÜ]?[a-zçğıöşü]{3,}\b',t) and not re.search(r'\b\d+(?:inci|ıncı|üncü|uncu)\b',t):reasons.add('number_word')
    if re.search(r'\b[A-ZÇİĞÖŞÜ](?:Partisi|Firması|Ortaklığı|Ülkesi|Üniversitesi|Şirketi|Holding|Belediyesi)\b',t):reasons.add('initial_join')
    if re.search(r'\b(?:adi|anonim|limited|limitet|kollektif|komandit|sermaye|kolektif)şirket\w*|\b(?:nama|hamile|emre)yazılı|\b(?:sır|defter)saklama\w*|\b(?:çek|bono|senet)üzerine|\b(?:türk|alman|fransız)vatandaş\w*',v):reasons.add('legal_compound')
    if re.search(r"^(?:\(o|o|©|•)\s+(?:[A-ZİŞĞÜÖÇ]|\d{3,})|[?!.]\s*[’'|<£©]+\Z|[,;][a-zçığıöşü]{3,}\b",t):reasons.add('residual_mark')
    if re.search(r'\w{2,}:\s+[a-zçğıöşü]{2,}',t) and not re.search(r'(?i)\b(?:örnek|soru|not|açıklama|tarih):',t):reasons.add('embedded_colon')
    if re.search(r'\b[a-zçğıöşü]{3,}(?:mesş|masş|mesir|masır|lığır|liğir|lerir|larıç|lerı[şç])\b',v):reasons.add('damaged_suffix')
    if re.search(r'\b[a-zçğıöşü]+(?:masında|mesinde|sında|sinde) dolayı\b',v):reasons.add('case_suffix')
    if field!='stem' and len(t)<34 and re.fullmatch(r'[IİiıLl1!VX,.\sve]+',t) and re.search(r'[lİıi1!]',t) and re.search(r'[IVX]|ve',t):reasons.add('roman_ocr')
    if field=='stem' and re.search(r'\bhangis\s+(?:tarafından|ile|hakkında|için)\b',v):reasons.add('incomplete_pronoun')
    if re.search(r'\b(?:tek|kendi|bir|her)\s+[a-zçğıöşü]{2}\s+(?:şına|şında|kında|rinde|sına|leşme)\b|\b(?:sakla|koru|bildir|açıkla)\s+yükümlülü',v):reasons.add('split_inflection')
    if field!='stem' and re.search(r'[.?!]\s+[A-E]\Z',t):reasons.add('option_leak')
    words=re.findall(r'[^\W\d_]+',v)
    for other in set(variants):
        if plain(other)==t:continue
        if low(other)==v and re.search(r'\b[A-Za-zÇĞİÖŞÜçğıöşü]+\s+[A-ZÇĞİÖŞÜ][a-zçğıöşü]{1,}',t):reasons.add('internal_case')
        alt=re.findall(r'[^\W\d_]+',low(other))
        if len(words)!=len(alt):continue
        for a,b in zip(words,alt):
            if a==b or min(len(a),len(b))<5:continue
            if a.endswith(('masına','mesine','sına','sine','mına','mine')) and b.endswith(('mına','mine','sına','sine')) and a[:-4]==b[:-4]:reasons.add('possessive_conflict')
            if (a not in {'meclis','meclisin','mecliste','meclisi','belirlenmesine','direnme','meclisinin'} and len(a)==len(b)) and sum(x!=y for x,y in zip(a,b))==1 and any(x+y in ('tl','lt','dc','cd','mn','nm','rn','nr','şs','sş','ğg','gğ')for x,y in zip(a,b)if x!=y):reasons.add('glyph_conflict')
    return reasons

def score(gold,out):
    combos=[Counter(),Counter()]
    errors=[];unknown=0
    for i,g in gold.items():
        item=out[int(i)]
        if g['uid']!=item['uid']:raise ValueError('Wrong reference')
        k,p,n=g['uid'].split('-')
        if sha(f'result12/{k}/sayfalar/{p}.png')!=g['page_sha']:raise ValueError('Page changed')
        if 'key_page' in g and sha(f"result12/{k}/sayfalar/{g['key_page']}.png")!=g['key_sha']:raise ValueError('Key page changed')
        for f in F:
            if f not in g:continue
            if f not in g['labels']:unknown+=1;continue
            bad=g['labels'][f]
            for j,alerts in enumerate((item['fields'][f]['flags'],item['fields'][f]['combined'])):
                combos[j][bool(alerts),bad]+=1
                if j and bool(alerts)!=bad:errors.append([i,f,'miss' if bad else 'false_alarm'])
    def rates(c):
        tp,fp,fn,tn=[c[x] for x in ((True,True),(True,False),(False,True),(False,False))]
        return dict(matrix=[tp,fp,fn,tn],precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),false_alarm=ratio(fp,fp+tn))
    return dict(previous=rates(combos[0]),current=rates(combos[1]),unlabelled=unknown,errors=errors)

def run():
    stats=read(OUT/'stats.json')
    if sha(DIR/'snapshot.json')!=stats['snapshot'] or sha(ROOT/'engine142.py')!=stats['code']:raise ValueError('Rerun engine142')
    db={q['id']:q for q in read(DIR/'snapshot.json')}
    out={o['id']:o for o in read(OUT/'audit.json')}
    if db.keys()!=out.keys():raise ValueError('Inventory mismatch')
    tokens=set()
    for i,o in out.items():
        q=db[i]
        for f,t in zip(F,[q['stem'],*q['choices']]):
            v=o['fields'][f]
            extra=checks(t,f,v['reads'].values())
            v['combined']=sorted(set(v['flags'])|extra)
            if v['combined']:tokens.update(re.findall(r'[^\W\d_]{4,}',low(t)))
        if any(v['combined'] for v in o['fields'].values()) and 'text' not in o['risks']:o['risks'].append('text')
        o['publish']=False
    known=local_morphology(tokens)
    if known is not None:save(OUT/'morphology.json',{w:w in known for w in sorted(tokens)})
    save(OUT/'review.json',list(out.values()))
    pids=priority()
    with open(OUT/'evidence.csv','w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file,delimiter=';')
        w.writerow(['ID','Kaynak','Öncelikli','Durum','Eşleşen bölge','Kök','A','B','C','D','E','Engeller','Kitap','Kayıt','Mevzuat'])
        for i,o in out.items():
            w.writerow([i,o['uid'],int(i in pids),o['stage'],o['source']['region_equal'],*[' / '.join(o['fields'][f]['combined'])for f in F],','.join(o['risks']),o['answer']['extracted'],o['answer']['db'],o['law']['current_check']])
    metrics={g:score(read(OUT/(g+'.json')),out)for g in ['reference120','final_gold','external_gold','blind_gold','more_gold','fresh_gold','unseen_gold']if (OUT/(g+'.json')).exists()}
    metrics.update(code=sha(__file__),morphology=known is not None,priority_alerts=[i for i in sorted(pids) if 'text' in out[i]['risks']])
    save(OUT/'results.json',metrics)
    print({k:v['current']['matrix'] for k,v in metrics.items()if isinstance(v,dict)})
if __name__=='__main__':run()

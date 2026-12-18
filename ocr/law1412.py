"""Offline, version-pinned legislative triage. Never publishes or writes to a DB."""
from pathlib import Path
from collections import Counter
import json, re, sys, hashlib

PINS = {'questions.json':'52d1379677d5c7318beb0a3eae0198802af9f33f5e5cf39c4ec2613f5a7daa70',
        'sources.json':'7d4daee55dd05f8df6b1297c1653c2fae9b716dc836c22375668490569cb57ec',
        'rules.txt':'af3ef80ce0e53818150d59c1a9e30f92a3e1ab714504e624622ced7d6006e98d'}
ABC = 'ABCDE'
NAMES = {'TTK':'6102','TBK':'6098','MÖHUK':'5718','TMK':'4721','ANAYASA':'2709',
         'İŞ KANUNU':'4857','TÜRK TİCARET KANUNU':'6102','TÜRK BORÇLAR KANUNU':'6098'}
BROKEN = re.compile(r'^(?:Tay|lay|Iyıl|Sgün|Togün|1O0gün|i5gün)$')
HOLDS = {5879,6072,6085}
TYPO = {5442,5444,5445,5879,6312,6345,6354}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(root, name):
    raw = (root/'input'/name).read_bytes()
    require(digest(raw) == PINS[name], name)
    return raw.decode('utf8')


def hints(q):
    refs = set()
    body = q['block']+' '+q['source']+' '+q['stem']
    for name, num in NAMES.items():
        for m in re.finditer(r'\b'+name+r"(?:[’']?(?:nın|nin|nun|nün))?\s*(?:m(?:adde)?\.?\s*|md\.\s*)(\d{1,4})(?:/(\d+))?\b",body,re.I):
            refs.add((num,m[1],m[2] or '', 'OCR'))
    for m in re.finditer(r"\b(\d{3,4})\s+sayılı\s+(?:Kanun|Yasa)(?:['’]un)?\s+m(?:d|adde)?\.?\s*(\d{1,4})(?:/(\d+))?", body,re.I):
        refs.add((m[1],m[2],m[3] or '', 'OCR'))
    a = q['limited']
    if a and a['article']!='-':
        num = re.search(r'1\.5\.(\d+)\.pdf',a['url'])
        if num:
            refs.update((num[1],x,'','14.8') for x in a['article'].split(','))
    return sorted(refs)


def build(root):
    bank = json.loads(load(root,'questions.json'))
    sources = {x['law_no']:x for x in json.loads(load(root,'sources.json'))}
    require(len(bank)==len({x['id'] for x in bank})==861 and len(sources)==18,'scope')
    rules = {}
    for line in load(root,'rules.txt').splitlines():
        ids,law,arts,expected,note = line.split('|')
        require(law in sources and sources[law]['content_hash'],law)
        for i in map(int,ids.split()):
            require(i not in rules,i)
            rules[i] = (law,arts.split(','),expected,note)
    files = [(root/'input'/f'search{k}.json').read_bytes() for k in range(9)]
    require(digest(b''.join(files))=='b269238172cc9388a167fa8fce5510eae35dc1277a56d6316789756cd460dfb6','search')
    search = {i:values for raw in files for i,*values in json.loads(raw)}
    result,links,slots = [],[],[]
    for q in bank:
        i = q['id']
        opts = q['choices']
        require(not q['publish_ready'] and len(opts)==5 and 0<=q['correct']<5,i)
        version = digest(json.dumps([q[k] for k in ('uid','stem','choices','correct','year','exam')],
                                    ensure_ascii=False).encode())
        law,arts,target,note = rules.get(i,('',[],None,''))
        old = '25' if i==6104 else None if i in (5369,5802) else target if law=='2709' else None
        reasons = []
        if q['text_open'] or i in TYPO or any(BROKEN.fullmatch(x) for x in opts):
            reasons.append('TEXT')
        if not law:
            reasons.append('NO_RULE')
        if i in HOLDS:
            reasons.append('AMBIGUOUS')
        if old is None:
            reasons.append('HISTORY')
        if i in (6104,5369,5802):
            reasons.append('CHANGED')
        if i==5368:
            reasons.append('DRAFT_ONLY')
        refs = hints(q)
        limited = {a+'/'+b for a,b,_,_ in refs}
        matched = []
        for letter,opt in zip(ABC,opts):
            valid = bool(law and i not in HOLDS and not BROKEN.fullmatch(opt))
            def grade(value):
                if not valid or value is None:
                    return None
                return opt==value
            guess = search[i][ABC.index(letter)]
            linked = [arts[ABC.index(letter)]] if len(arts)==5 else arts
            if i==5958 and letter=='E':
                linked=linked+['74/4']
            slot = dict(search_only=guess,also_in_book_or_prior=bool(guess and guess in limited),id=i,version=version,option=letter,text=opt,exam_match=grade(old),
                        current_match=grade(target),basis=note,expected=target,exam_expected=old,
                        law=law,articles=linked)
            slots.append(slot)
            matched.append(slot['current_match'])
            for ref in linked:
                art,para=ref.split('/')
                links.append(dict(id=i,version=version,option=letter,law=law,article=art,
                                  paragraph=para,source_hash=sources[law]['content_hash'],
                                  decision=slot['current_match'],exam=slot['exam_match'],
                                  basis=note,url=sources[law]['source_url']))
        unique = None not in matched and matched.count(True)==1
        if unique and not matched[q['correct']]:
            reasons.append('CONFLICT')
        if not unique:
            reasons.append('UNPROVEN')
        comparison = ('DEGISMIS' if i in (6104,5369,5802) else 'TARTISMALI' if i in HOLDS
                      else 'GUNCEL' if old is not None else None)
        result.append(dict(id=i,version=version,year=q['year'],category=q['category'],
                           prior=q['prior'],date_precision='YEAR',historical_proof='PENDING',source_check='ORIGINAL_AND_CURRENT' if law in ('4857','6102') and i not in HOLDS else 'CONSOLIDATED_NOTES' if law=='2709' else 'PENDING',source_type='cikmis',book=ABC[q['correct']],
                           unique=unique,comparison=comparison,rule=note,hints=refs,
                           current=target,historical=old,blocks=reasons,
                           status='NEEDS_MANUAL_REVIEW',publish_ready=False))
    require(len(slots)==4305 and set(rules)<={q['id'] for q in bank},'coverage')
    return dict(manual_review=result,options=slots,links=links,
                alerts=[r for r in result if r['blocks']],
                review_candidates=[r for r in result if not r['blocks']])


if __name__=='__main__':
    root=Path(sys.argv[1])
    out=root/'result'
    out.mkdir(exist_ok=True)
    for name,rows in build(root).items():
        (out/(name+'.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')
        print(name,len(rows))

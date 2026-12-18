"""Offline 14.10. Replay evidence-bound text decisions, never write to a database."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib, json, re, html, copy, sys

def require(value,why):
    if not value:raise ValueError(why)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(p):
    return json.loads(p.read_bytes())

def write(p,obj):
    p.write_bytes(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2).encode())

def priority(data,x):
    t=' '.join([x['before'],x['after']])
    kinds=set(data.get('types',[]))
    high=kinds & {'polarity','duration','number','roman','scope','boundary'}
    if re.search(r'değil|yanlış|olamaz|maz\b|mez\b|en az|en çok|süre|\d|%|\b[IV]+\b|[A-E]\)',t,re.I):
        high.add('sensitive_text')
    if data.get('result') in ('mixed','option_boundary','stem_boundary','unlocated') or x['id']==5368:
        high.add('boundary')
    return (1 if high else 2),sorted(high or kinds or {'spelling'})

def get(q,f):
    return q['stem'] if f=='stem' else q['choices']['ABCDE'.index(f)]

def checks(x,r,base,proof):
    i=x['id']; f=x['field']
    require(f in ('stem',*'ABCDE') and x['uid']==r['evidence']['audit148']['uid'],'field')
    require(x['source_hash']==r['source_hash'] and r['source_type']=='cikmis','binding')
    require(get(base,f)==x['before'] and x['after'].strip(),'text')
    require(x['proof'],'no image')
    for name,h in x['proof'].items():
        require(name.startswith(str(i)+'_') and Path(name).name==name and sha(proof/name)==h,'proof')
    require(not x['print_issue'] or x['hold'],'print hold')

def run(root):
    p=root/'private';proof=root/'proof'
    for fn,h in [('audit_manifest','39e2e2da8949c12166dd3d45b3df6fb9af5a6f0caa4e09088eee1da693294823'),
                 ('diff','aca4b2e048394991d389bfd8dbf8ad8a0674f35e7540b1a02d6f7aa0f2dbe6c6'),
                 ('ledger','6ee282acc07725d6f2b31bcd49540cc0a6229511019bd4d76aec084b8d970431')]:
        require(sha(p/(fn+'.json'))==h,'stale '+fn)
    rows=load(p/'audit_manifest.json')['records']
    db={r['question_id']:r for r in rows if r['source_type']=='cikmis'}
    diffs={d['id']:d for d in load(p/'diff.json')}
    require(len(db)==861 and len(diffs)==141,'inventory')
    ledger=load(p/'ledger.json')
    by={(x['id'],x['field']):x for x in ledger}
    require(len(ledger)==len(by)==441,'ledger')
    groups=defaultdict(list); events=[]; reviews=[]; patches=[];drafts=[]
    for i,r in db.items():
        e=r['evidence'];q=e['snapshot'];base=copy.deepcopy(q)
        if i in diffs:
            d=diffs[i];require(not d['publish_ready'],'prior publication')
            for f,v in d['fields'].items():
                require(v['before']==(q['correct'] if f=='correct' else get(q,f)),'prior version')
                if i==5368:continue
                if f=='stem':base['stem']=v['after']
                elif f=='correct':require(v['before']==v['after'],'prior index drift')
                else:base['choices']['ABCDE'.index(f)]=v['after']
        issues=[v for v in e['events'] if v['list'] in ('remaining','held')]
        if not issues and r['text_status']=='NEEDS_MANUAL_REVIEW':
            issues=[dict(list='extra',data=dict(field='E' if i==6192 else 'stem'))]
        for issue in issues:
            data=issue['data'];f=data['field'];x=by[i,f]
            require(issue['list'] in x['lists'] and data.get('record',x['before'])==x['before'],'event')
            pr,types=priority(data,x)
            groups[i,f].append((pr,issue['list'],types,data))
        if not issues:continue
        changed=[]
        for key in sorted({(i,v['data']['field']) for v in issues}):
            x=by[key];f=x['field'];checks(x,r,base,proof)
            require(sorted(x['lists'])==sorted(v[1] for v in groups[key]),'coverage')
            edited=x['after']!=x['before']
            flags=(['OCR_ERROR'] if edited else [])+(['PRINT_ERROR'] if x['print_issue'] else [])
            outcome='NEEDS_VISUAL_CHECK' if x['hold'] else 'REPAIR_DRAFT' if edited else 'SOURCE_MATCH'
            ans=f=='ABCDE'[q['correct']]
            info=dict(id=i,field=f,category=r['category'],priority=min(v[0] for v in groups[key]),
                      errors=flags or (['UNDETERMINED'] if x['hold'] else ['NONE']),
                      outcome=outcome,correct_option=ans,note=x['note'],publish_ready=False,
                      proof=list(x['proof']),uid=x['uid'],before=x['before'],after=x['after'])
            reviews.append(info)
            for pr,kind,types,data in groups[key]:
                events.append(dict(**info,queue=kind,risks=types,reason=data.get('state',data.get('reasons','legacy'))))
            if edited:
                require(i!=5368,'special conflict')
                if f=='stem':base['stem']=x['after']
                else:base['choices']['ABCDE'.index(f)]=x['after']
                patches.append(info);changed.append(f)
        if changed:
            require(len(set(base['choices']))==5 and base['correct']==q['correct'],'invalid output')
            drafts.append(dict(id=i,stem=base['stem'],choices=base['choices'],correct=q['correct'],
                              fields=changed,publish_ready=False,status='NEEDS_MANUAL_REVIEW',
                              previous_legal_review_valid=False))

    require(groups.keys()==by.keys() and len(events)==443,'count')
    def order(x):return x['priority'],x['uid'].split('-')[0] not in ('ticaret','milletlerarasi'),x['id'],x['field']
    events.sort(key=order);reviews.sort(key=order)
    visual=[x for x in reviews if x['outcome']=='NEEDS_VISUAL_CHECK']
    pending={x['id'] for x in visual}
    manual=[];summary={}
    for tag in ['all','ticaret','milletlerarasi','anayasa','is']:
        bank={i:r for i,r in db.items() if tag=='all' or r['evidence']['audit148']['uid'].split('-')[0]==tag}
        a=[x for x in reviews if x['id'] in bank]
        ids={x['id']for x in a}
        original={x['id'] for x in events if x['queue']!='extra' and x['id'] in bank}
        blocked={i for i,r in bank.items() if r['answer_key_status'] in ('unresolved','conflict')}
        corrected=[x for x in patches if x['id'] in bank]
        summary[tag]=dict(pool=len(bank),old_text=len(original),key_only=len(blocked-original),
            old_failed=len(original|blocked),extra=len(ids-original),questions=len(ids),
            open_text=len(ids&pending),fields=len(a),decisions=Counter(x['outcome']for x in a),
            edits=len(corrected),edited_questions=len({x['id'] for x in corrected}),
            selected=sum(x['correct_option'] for x in corrected),priorities=Counter(x['priority'] for x in a))
        if tag=='all':
            for i in sorted(ids):
                manual.append(dict(id=i,status='NEEDS_MANUAL_REVIEW',publish_ready=False,
                    text_open=i in pending,answer_open=i in blocked,
                    needs_legal_check=True,duplicate_status=db[i]['duplicate_status']))
        if tag in ('ticaret','milletlerarasi'):
            write(p/(tag+'.json'),[dict(id=i,text_event=i in original,key_open=i in blocked,extra=i in ids-original,
                pending_text=i in pending,publish_ready=False) for i in sorted(ids|blocked)])
    for name,data in [('events',events),('fields',reviews),('patches',patches),('drafts',drafts),
                      ('NEEDS_VISUAL_CHECK',visual),('manual_review',manual),('summary',summary),
                      ('answer_text_review',[x for x in patches if x['correct_option']])]:
        write(p/(name+'.json'),data)
    return summary

def render(root):
    esc=lambda s:html.escape(str(s))
    buf=['''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>14.10 Metin incelemesi</title><style>body{font:16px/1.5 system-ui;max-width:1000px;color:#15304a;margin:24px auto;padding:0 12px;background:#eff4f6}details{background:white;padding:13px;margin:9px auto}summary{cursor:pointer;font-weight:bold}img{max-width:100%;display:block}p{white-space:pre-wrap}ins{color:#006650;text-decoration:none}</style>
<h1>14.10 Metin incelemesi</h1><p>Önce riskli alanlar, ardından diğer alanlar. Görselleri görmek için arşivi tamamen çıkarın. Kaynakla eşleşme yayın onayı sağlamaz.</p>''']
    labels=dict(SOURCE_MATCH='Metin eşleşti',REPAIR_DRAFT='Onarım taslağı',NEEDS_VISUAL_CHECK='İnceleme açık')
    for x in load(root/'private/fields.json'):
        buf.append(f"""<details><summary>#{x['id']} / {esc(x['field'])} — {labels[x['outcome']]} — {esc(x['category'])}</summary>
<p>{esc(x['uid'])} — Öncelik {x['priority']}</p><b>Kayıt</b><p>{esc(x['before'])}</p>""")
        if x['before']!=x['after']:buf.append('<b>Taslak</b><p><ins>'+esc(x['after'])+'</ins></p>')
        buf.append('<p>'+esc(x['note'])+'</p>')
        for file in x['proof']:buf.append('<img loading="lazy" src="proof/'+esc(file)+'" alt="'+esc(file)+'">')
        buf.append('</details>')
    (root/'inceleme.html').write_bytes((''.join(buf)+'</html>').encode())

if __name__=='__main__':
    root=Path(sys.argv[1])
    print(run(root))
    render(root)

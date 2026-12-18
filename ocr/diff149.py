from pathlib import Path
import hashlib,json,zipfile
def sha(t):return hashlib.sha256(t.encode()).hexdigest()
def hashes(q):
    return ''.join(sha(str(v)) for v in [q['stem'],*q['choices'],q['correct'],q['category'],q['p'],q['title'],q['y'],q['source']])
def load(archive):
    with zipfile.ZipFile(archive) as z:
        body=z.read('private/audit_manifest.json')
        if hashlib.sha256(body).hexdigest()!='39e2e2da8949c12166dd3d45b3df6fb9af5a6f0caa4e09088eee1da693294823':
            raise ValueError('unrecognized phase 0 manifest')
        return [r for r in json.loads(body)['records'] if r['draft_available']]
def query(rows):
    values=',\n'.join("(%d,'%s')"%(r['question_id'],sha(hashes(r['evidence']['snapshot']))) for r in rows)
    expr="||\n".join("encode(sha256(convert_to(("+x+")::text,'UTF8')),'hex')" for x in
        ['q.stem',*[f'q.choices->>{i}' for i in range(5)],'q.correct','q.category','q.source_page','q.exam_name','q.exam_year','q.source'])
    return f"""WITH expected(id,fp) AS (VALUES
{values}
), checks AS (
 SELECT e.id, q.id IS NOT NULL AS found,
 (q.active IS FALSE AND q.question_type='exam' AND jsonb_array_length(q.choices)=5
 AND q.correct BETWEEN 0 AND 4) IS TRUE AS eligible,
 encode(sha256(convert_to({expr},'UTF8')),'hex') AS live_sha,
 e.fp as expected_sha
 FROM expected e LEFT JOIN game_private.questions q ON q.id=e.id
)
SELECT id,found,eligible,live_sha,live_sha IS NOT DISTINCT FROM expected_sha AS matches
FROM checks ORDER BY id;"""

import re,collections,html,argparse

def check(ok,reason):
    if not ok:raise ValueError(reason)

def split_stem(stem,tail):
    if not tail:
        return {"prefix":"","items":[],"question":stem}
    check(stem.count(tail)==1,"ambiguous tail")
    stop=stem.index(tail)
    tokens=list(re.finditer(r"(?<!\S)(?:[Iil1VNMWHİL]{1,4}\.{1,2}|il|^\.)(?=\s)",stem[:stop]))
    check(len(tokens)>=2,"missing premise markers")
    starts=[m.start() for m in tokens]+[stop]
    result=dict(prefix=stem[:starts[0]],items=[stem[a:b] for a,b in zip(starts,starts[1:])],question=stem[stop:])
    check(result["prefix"]+''.join(result["items"])+result["question"]==stem,"lossy split")
    return result

def pair(a,b):
    return {"before":a,"after":b,"changed":a!=b}

def view(q):
    check(len(q['choices'])==5 and len(set(q['choices']))==5 and type(q['correct']) is int and 0<=q['correct']<5,'choices')
    return dict(stem=q['stem'],**dict(zip('ABCDE',q['choices'])),correct=q['correct'])

def compare(row,live,anchors):
    i=row['question_id']; e=row['evidence']
    old=e['snapshot']; special=i==5368
    new=e['special148'] if special else e['draft147']
    check(row['source_type']=='cikmis' and not row['publish_ready'] and new['publish'] is False,'scope')
    check(live['id']==new['id']==old['id']==i and all(live[x] is True for x in ('found','eligible','matches'))
          and live['live_sha']==sha(hashes(old)),'live mismatch')
    a,b=view(old),view(new)
    fields={k:pair(a[k],b[k]) for k in a}
    changes=[k for k,v in fields.items() if v['changed']]
    before,after=old['correct'],new['correct']
    selected=pair(old['choices'][before],new['choices'][after])
    if special:
        check((before,after)==(1,0) and not selected['changed'] and row['answer_key_status']=='conflict','special')
    else:
        check(before==after,'index drift')
        patch=e['patch147']['changes']
        check(len(changes)==len(patch) and set(changes)=={p['field'] for p in patch},'unexpected fields')
        for p in patch:
            check(p['old']==a[p['field']] and p['new']==b[p['field']] and p['id']==i,'patch mismatch')
        review=e['selected_review']
        check(bool(review)==selected['changed'],'selected scope')
        if review:
            check(review['field']=='ABCDE'[before] and review['old']==selected['before']
                  and review['new']==selected['after'] and review['id']==i,'selected text')
    parts=pair(*[split_stem(v['stem'],anchors.get(str(i))) for v in (old,new)])
    if special:check([len(parts[k]['items']) for k in ('before','after')]==[5,4],'premise counts')
    return dict(id=i,category=row['category'],uid=new['uid'],live_sha=live['live_sha'],
                fields=fields,changed=changes,selected=selected,structure=parts,
                key=row['answer_key_status'],previous_ready=row['previous_ready'],
                reasons=row['review_reasons'],publish_ready=False,status="NEEDS_MANUAL_REVIEW")

def run(rows,live,anchors):
    group={r['id']:r for r in live}
    check(len(rows)==len(group)==len(live)==141 and {r['question_id'] for r in rows}==group.keys(),'ID set')
    result=[compare(r,group[r['question_id']],anchors) for r in rows]
    count=collections.Counter(k for x in result for k in x['changed'])
    def ids(pred):return [x['id'] for x in result if pred(x)]
    selected=ids(lambda x:x['selected']['changed'])
    check(len(selected)==35 and ids(lambda x:'correct'in x['changed'])==[5368],'index exceptions')
    check(sum(len(x['changed'])for x in result if x['id']!=5368)==223,'field count')
    return result,dict(total=len(result),counts=count,fields=sum(count.values()),selected=selected,
                       premises=ids(lambda x:x['structure']['before']['items']),
                       changed_premises=ids(lambda x:x['structure']['before']['items']!=x['structure']['after']['items']),
                       open_keys=ids(lambda x:x['key'] in ('unresolved','conflict')),
                       prior_ready=ids(lambda x:x['previous_ready']),by_subject=collections.Counter(x['category']for x in result))

def render(result):
    import itertools
    esc=lambda s:html.escape(str(s))
    out=['''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Hukuk Arena 14.9</title>
<style>body{font:16px/1.55 system-ui;color:#173249;background:#f3f6f8;max-width:1080px;margin:2rem auto;padding:0 1rem}details{background:white;margin:12px 0;padding:16px;border:1px solid #c7d5dc;border-radius:8px}summary{cursor:pointer;font-weight:600}table{border-collapse:collapse;width:100%;table-layout:fixed}td,th{text-align:left;padding:8px;border:1px solid #c7d5dc;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere}th:first-child{width:16%}th{background:#e5eef5}.change td:nth-child(2){background:#fff0df}.change td:last-child{background:#ddf5ee}@media(max-width:640px){td,th{font-size:13px;padding:4px}}</style>
<h1>Hukuk Arena 14.9</h1><p>141 soru ve 229 alan farkı. Turuncu hücreler canlı sürümü, yeşil hücreler öneriyi gösterir. Renkler onay anlamına gelmez. Öncüller ham metindeki sırayla gösterilir. Tüm kayıtlar incelemededir.</p>''']
    for r in sorted(result,key=lambda x:(x['id']!=5368,not x['selected']['changed'],x['id'])):
        i=r['id'];f=r['fields'];ix=f['correct'];old=ix['before'];new=ix['after']
        badge='Tam kaynak çelişkisi' if i==5368 else 'Doğru şık metni değişti' if r['selected']['changed'] else 'Taslak'
        if r['key']=='unresolved':badge+=' / Anahtar açık'
        out.append(f'<details id="q{i}" {"open" if i==5368 else ""}><summary>#{i} — {esc(r["category"])} — {badge} — {"ABCDE"[old]} → {"ABCDE"[new]}</summary><p>{esc(r["uid"])} / {len(r["changed"])} alan farkı</p><table><tr><th>Alan</th><th>Canlı</th><th>Taslak</th></tr>')
        def tr(k,v):
            out.append('<tr class="'+('change' if v['changed'] else '')+'"><td>'+k+'</td><td>'+esc(v['before'])+'</td><td>'+esc(v['after'])+'</td></tr>')
        tr('Kök',f['stem'])
        parts=r['structure']
        for j,(a,b) in enumerate(itertools.zip_longest(parts['before']['items'],parts['after']['items'],fillvalue='—')):
            tr('Öncül '+str(j+1),pair(a,b))
        for k in 'ABCDE':tr(k,f[k])
        tr('İndeks (0–4)',ix)
        tr('Seçili metin',r['selected'])
        out.append('</table></details>')
    return '\n'.join(out)+'</html>'


def staging(rows,sql):
    payload=json.dumps(rows,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    check('$ha149$' not in payload,'delimiter')
    sig=sha(payload)
    name='game_private.ha_stage_149_'+sig[:12]
    guard=f"""DO $guard$
BEGIN
 IF (SELECT count(*) FROM {name}) <> 1 OR NOT EXISTS
 (SELECT 1 FROM {name} WHERE encode(sha256(convert_to(body,'UTF8')),'hex')='{sig}')
 THEN RAISE EXCEPTION 'staging data changed'; END IF;
END $guard$;
"""
    preflight=sql.rstrip(';')
    up=f"""-- OPTIONAL STAGING ONLY. DO NOT APPLY WITHOUT APPROVAL.
BEGIN ISOLATION LEVEL REPEATABLE READ;
SET LOCAL lock_timeout='3s';
DO $guard$
BEGIN
 IF (SELECT count(*) FROM ({preflight}) checks WHERE found AND eligible AND matches)<>141
 THEN RAISE EXCEPTION 'input mismatch'; END IF;
END $guard$;
CREATE TABLE {name} (singleton boolean PRIMARY KEY CHECK(singleton), body text NOT NULL);
REVOKE ALL ON {name} FROM PUBLIC,anon,authenticated;
ALTER TABLE {name} ENABLE ROW LEVEL SECURITY;
INSERT INTO {name} VALUES (true,$ha149${payload}$ha149$);
{guard}COMMIT;
"""
    down=f"""-- Only the unchanged, isolated staging table created by this run.
BEGIN;
SET LOCAL lock_timeout='3s';
LOCK TABLE {name} IN ACCESS EXCLUSIVE MODE;
{guard}DROP TABLE {name} RESTRICT;
COMMIT;
"""
    return up,down


def export(archive,out):
    rows=load(archive)
    def read(name):return json.loads((out/name).read_bytes())
    result,stats=run(rows,read('live.json'),read('anchors.json'))
    check(len(stats['premises'])==14,'premise coverage')
    sql=query(rows)
    up,down=staging(result,sql)
    for name,v in [('diff',result),('summary',stats),('selected35',[x for x in result if x['selected']['changed']]),
                   ('manual_review',[{k:x[k] for k in ('id','status','reasons','key','publish_ready')} for x in result])]:
        (out/(name+'.json')).write_bytes(json.dumps(v,ensure_ascii=False,indent=2).encode())
    for name,v in [('dry_run.sql',sql),('stage_only.sql',up),('rollback_stage.sql',down),('compare.html',render(result))]:
        (out/name).write_bytes(v.encode())
    print(stats)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('archive',type=Path)
    cli.add_argument('out',type=Path)
    args=cli.parse_args()
    export(args.archive,args.out)

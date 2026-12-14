-- Apply once after pdf8.sql and completion of the 8.0 reader jobs.
create materialized view if not exists ha8.triage81 as  WITH reads AS MATERIALIZED (
         SELECT e.id,
            x.family,
            ha8.sig(x.doc) AS sig,
            (((x.doc -> 'source_page'::text) IS DISTINCT FROM (e.reference -> 'source_page'::text)) OR ((x.doc -> 'number'::text) IS DISTINCT FROM (e.reference -> 'number'::text)) OR ((x.doc ->> 'book'::text) IS DISTINCT FROM e.book)) AS bad_ref
           FROM (ha8.evidence e
             CROSS JOIN LATERAL ( VALUES ('tess'::text,e.candidate), ('tess'::text,(e.regions -> 'tesseract'::text)), ('paddle'::text,(e.regions -> 'paddle'::text)), ('tess'::text,((e.data -> 'readings'::text) -> 'visual'::text)), ('tess'::text,((e.data -> 'readings'::text) -> 'enhanced'::text)), ('paddle'::text,((e.data -> 'readings'::text) -> 'paddle'::text)), ('layer'::text,(e.native_data -> 'pdfium'::text)), ('layer'::text,(e.native_data -> 'pymupdf'::text)), ('layer'::text,(e.native_data -> 'pdfplumber'::text))) x(family, doc))
          WHERE (jsonb_typeof(x.doc) = 'object'::text)
        ), metrics AS (
         SELECT b_1.id,
            count(r.sig) AS readings,
            count(DISTINCT r.family) AS families,
            bool_or(r.bad_ref) AS bad_ref,
            count(DISTINCT r.sig) AS versions,
            bool_or(((r.sig -> 0) IS DISTINCT FROM (b_1.cur -> 0))) AS stem_diff,
            bool_or(((r.sig -> 1) IS DISTINCT FROM (b_1.cur -> 1))) AS choices_diff,
            bool_or(((r.sig -> 2) IS DISTINCT FROM (b_1.cur -> 2))) AS key_diff,
            bool_or((((r.sig -> 3) IS DISTINCT FROM (b_1.cur -> 3)) OR ((r.sig -> 4) IS DISTINCT FROM (b_1.cur -> 4)))) AS exam_diff,
            bool_or((r.sig = b_1.cur)) AS matched,
            bool_or(((r.family = 'paddle'::text) AND (r.sig = b_1.cur))) AS paddle_match,
            bool_or(((r.family = 'tess'::text) AND (r.sig = b_1.cur))) AS tess_match
           FROM (( SELECT bank.id,
                    ha8.sig(bank.original) AS cur
                   FROM ha8.bank) b_1
             LEFT JOIN reads r USING (id))
          GROUP BY b_1.id
        )
 SELECT m.id,
    m.readings,
    m.families,
    m.bad_ref,
    m.versions,
    m.stem_diff,
    m.choices_diff,
    m.key_diff,
    m.exam_diff,
    m.matched,
    m.paddle_match,
    m.tess_match,
    b.category,
    b.initial_fp,
    now() AS measured,
        CASE
            WHEN (b.category = 'Milletlerarası Kamu Hukuku'::text) THEN 'excluded'::text
            WHEN ((b.decision = 'ambiguous'::text) OR m.bad_ref) THEN 'mapping'::text
            WHEN (m.readings = 0) THEN 'missing'::text
            WHEN m.key_diff THEN 'answer'::text
            WHEN (m.stem_diff OR m.choices_diff) THEN 'content'::text
            WHEN m.exam_diff THEN 'exam_only'::text
            WHEN ((m.families >= 2) AND (m.versions = 1) AND m.matched) THEN 'cross_match'::text
            ELSE 'single_family'::text
        END AS bucket
   FROM (metrics m
     JOIN ha8.bank b USING (id));
create unique index if not exists triage81_id on ha8.triage81(id);
revoke all on ha8.triage81 from public,anon,authenticated;
-- Compare independent reader families using stored, mapped PDF evidence only.
create or replace view ha8.read81 as
select e.id,x.engine,split_part(x.engine,':',1) family,x.doc
from ha8.evidence e cross join lateral (values
 ('tess:6',e.candidate),('tess:73',e.regions->'tesseract'),('paddle:73',e.regions->'paddle'),
 ('tess:visual',e.data->'readings'->'visual'),('tess:enhanced',e.data->'readings'->'enhanced'),('paddle:8',e.data->'readings'->'paddle'),
 ('layer:pdfium',e.native_data->'pdfium'),('layer:pymupdf',e.native_data->'pymupdf'),('layer:plumber',e.native_data->'pdfplumber')) x(engine,doc)
where jsonb_typeof(x.doc)='object' and x.doc->'source_page'=e.reference->'source_page'
and x.doc->'number'=e.reference->'number' and x.doc->>'book'=e.book;
revoke all on ha8.read81 from public,anon,authenticated;
create or replace function ha8.fields81(c jsonb) returns jsonb language sql immutable strict set search_path=pg_catalog as $$
select jsonb_build_object('stem',ha8.canon(c->>'stem'),'A',ha8.canon(c->'choices'->>0),'B',ha8.canon(c->'choices'->>1),
'C',ha8.canon(c->'choices'->>2),'D',ha8.canon(c->'choices'->>3),'E',ha8.canon(c->'choices'->>4),
'exam',jsonb_build_array(ha8.canon(c->>'exam_name'),c->'exam_year'),'correct',c->'correct')
$$;
revoke all on function ha8.fields81(jsonb) from public,anon,authenticated;
create materialized view ha8.diff81 as
with parts as materialized (
 select r.id,engine,family,k,v from ha8.read81 r cross join lateral jsonb_each(ha8.fields81(doc)) j(k,v)
 where v<>'null'::jsonb and v<>'""'::jsonb
), votes as (
select id,k,v,array_agg(engine order by engine) engines,count(distinct family) families from parts group by id,k,v
), ranked as (
select *,count(*) filter(where families>=2) over(partition by id,k) winners from votes
)
select r.id,r.k,count(*) variants,max(families) support,
jsonb_agg(jsonb_build_object('text',v,'via',engines,'families',families) order by families desc, v) options,
(jsonb_agg(v) filter(where families>=2 and winners=1))->0 consensus
from ranked r group by r.id,r.k;
create unique index diff81_key on ha8.diff81(id,k);
revoke all on ha8.diff81 from public,anon,authenticated;
create materialized view ha8.repairs82 as
with fix as materialized (
 select d.id,jsonb_object_agg(d.k,d.consensus) patch,array_agg(d.k order by d.k) changed
 from ha8.diff81 d join ha8.triage81 t using(id) join ha8.bank b using(id)
 join ha8.diff81 answer on answer.id=d.id and answer.k='correct'
 where t.bucket in ('exam_only','content') and not t.key_diff
 and answer.variants=1 and answer.consensus=b.original->'correct'
 and d.k<>'correct' and d.variants=1 and d.consensus is not null
 and d.consensus<>ha8.fields81(b.original)->d.k
 group by d.id
), proposed as materialized (
 select id,initial_fp,changed,original,original||jsonb_build_object('active',false,
 'stem',coalesce(patch->'stem',original->'stem'),
 'exam_name',coalesce(patch->'exam'->0,original->'exam_name'),
 'exam_year',coalesce(patch->'exam'->1,original->'exam_year'),
 'choices',(select jsonb_agg(coalesce(patch->chr(65+i),original->'choices'->i) order by i) from generate_series(0,4)i)) draft
 from fix join ha8.bank using(id)
)
select p.id,p.initial_fp,p.changed,p.draft,ha8.critical(p.original) is distinct from ha8.critical(p.draft) critical, now() created
from proposed p join game_private.questions q using(id) join ha8.evidence e using(id)
where game_private.ha_hash(q)=p.initial_fp and e.data->>'reason' is distinct from 'invalid'
 and not exists(select from game_private.question_reports r where r.question_id=p.id and not r.resolved)
 and (select count(distinct lower(ha8.canon(v))) from jsonb_array_elements_text(draft->'choices') v where ha8.canon(v)<>'')=5
 and length(draft->>'stem') between 20 and 8000 and regexp_count(draft->>'stem','[?]')=1
 and length(draft->>'exam_name') between 2 and 200 and (draft->>'exam_year')::int between 1900 and extract(year from current_date)
 and concat(draft->>'exam_name',draft->>'stem',draft->>'choices') !~ '[|�]|Çözüm:|Cevap [A-E][''’]';
create unique index repairs82_id on ha8.repairs82(id);
revoke all on ha8.repairs82 from public,anon,authenticated;

CREATE OR REPLACE FUNCTION ha8.dashboard(p jsonb)
 RETURNS jsonb
 LANGUAGE sql
 STABLE
 SET search_path TO 'pg_catalog'
AS $function$
with pool as materialized(select s.*,t.bucket,r.id is not null repaired from ha8.summary s join ha8.triage81 t using(id) left join ha8.repairs82 r using(id)),
subjects as (select category,count(*) n,count(*)filter(where readable) readable,count(*)filter(where checked_ok) verified,
count(*)filter(where stage=1 and active) ready,count(*)filter(where held) held,count(*)filter(where recovered) recovered,
count(*)filter(where stage in(3,5,6)) errors from pool group by 1 order by 1),
filtered as (select * from pool where (coalesce(p->>'bucket','')='' or bucket=p->>'bucket' or (p->>'bucket'='draft' and repaired)) and (coalesce(p->>'stage','')='' or stage::text=p->>'stage')
and (coalesce(p->>'category','')='' or category=p->>'category') and (coalesce(p->>'qid','')='' or id::text=p->>'qid')),
page as (select * from filtered order by id limit 8 offset greatest(0,(p->>'offset')::int)),
items as (select s.id,s.category,s.book,s.page,s.num,s.stage,s.decision,s.region_state,s.reason,s.flags,s.updated,s.bucket,r.draft-'explanation' repair,r.changed, coalesce((select jsonb_agg(jsonb_build_object('k',d.k,'base',ha8.fields81(to_jsonb(q))->d.k,'options',d.options) order by d.k) from ha8.diff81 d where d.id=s.id and (d.variants>1 or d.options->0->'text' is distinct from ha8.fields81(to_jsonb(q))->d.k)),'[]'::jsonb) diff,
e.original-'explanation' old,to_jsonb(q)-'explanation' current,coalesce(f.draft,e.proposal)-'explanation' proposal,
ha8.critical(coalesce(r.draft,e.proposal)) is distinct from ha8.critical(to_jsonb(q)) critical,
(e.regions->'paddle')-'explanation' paddle
from page s join game_private.questions q using(id) join ha8.evidence e using(id) left join ha8.repairs82 r on r.id=s.id and r.initial_fp=game_private.ha_hash(q) left join ha8.format_drafts f on f.id=s.id and s.stage=2)
select jsonb_build_object('total',(select count(*) from filtered),'subjects',(select jsonb_agg(t) from subjects t),
'rows',coalesce((select jsonb_agg(t order by id) from items t),'[]'::jsonb),
'stats',(select jsonb_build_object('repairs',count(*) filter(where repaired),'total',count(*),'active',count(*) filter(where active),'verified',count(*)filter(where checked_ok),
'ready',count(*)filter(where stage=1 and active),'readable',count(*)filter(where readable),'held',count(*)filter(where held),
'region',count(region_state),'attempted',count(*)filter(where attempted),'recovered',count(*)filter(where recovered),'formatted',(select count(*) from ha8.format_drafts),
'errors',count(*)filter(where stage in (3,5,6)),'excluded',count(*)filter(where excluded),'updated',max(updated),'refreshed',max(refreshed)) from pool))
$function$
;
revoke all on function ha8.dashboard(jsonb) from public,anon,authenticated;

do $$ declare x jsonb; begin
if exists(select from ha8.repairs82 r join ha8.bank b using(id) join ha8.triage81 t using(id)
where t.bucket in ('answer','mapping','missing','excluded') or r.draft->'correct'<>b.original->'correct'
or r.draft->>'active'<>'false' or jsonb_array_length(r.draft->'choices')<>5
or exists(select from unnest(r.changed) k1 left join ha8.diff81 d on d.id=r.id and d.k=k1
where d.variants is distinct from 1 or d.support<2 or d.consensus is distinct from ha8.fields81(r.draft)->k1)) then raise exception 'Bad evidence'; end if;
if has_table_privilege('authenticated','ha8.repairs82','select') or has_table_privilege('anon','ha8.diff81','select') then raise exception 'Access'; end if;
if not exists(select from pg_proc where oid='public.game_action(text,jsonb)'::regprocedure and position('bakımda' in prosrc)>0) then raise exception 'Maintenance';end if;
x:=ha8.dashboard('{"bucket":"draft"}');
if (x->>'total')::int<>(select count(*) from ha8.repairs82) or exists(select from jsonb_array_elements(x->'rows') v where v->>'repair' is null or jsonb_array_length(v->'diff')=0) then raise exception 'Bad dashboard';end if;
end$$;

create or replace view ha8.input84 as
select q.id,game_private.ha_hash(q) fp,md5(coalesce(q.explanation,'')) explanation_fp,q.category,q.stem,q.choices,q.correct,q.explanation,q.exam_year
from game_private.questions q join ha8.bank b using(id) where q.question_type='exam' and q.category<>'Milletlerarası Kamu Hukuku' and b.category<>'Milletlerarası Kamu Hukuku';
create table ha8.law84(id bigint,fp text,explanation_fp text,edition text,result jsonb not null,created timestamptz default now(),primary key(id,fp,explanation_fp,edition));
revoke all on ha8.input84,ha8.law84 from public,anon,authenticated;
create or replace function game_private.pdf84_rpc(action text,payload jsonb) returns jsonb
language plpgsql security definer set search_path=pg_catalog as $$
declare sources jsonb; version_key text; item jsonb; outrows jsonb;
begin
if game_private.is_ocr_importer() is not true then raise exception 'Importer required' using errcode='42501';end if;
select jsonb_agg(jsonb_build_object('law',law_no,'url',source_url,'sha',content_hash) order by law_no)
into sources from game_private.legislation_sources where status='unchanged' and content_hash ~ '^[0-9a-f]{64}$'
and last_success_at>now()-interval '48 hours';
version_key:=md5(sources::text);
if version_key is null then raise exception 'No recent verified sources';end if;
if action='v84_sources' then return jsonb_build_object('sources',sources,'edition',version_key); end if;
if payload->>'edition' is distinct from version_key then raise exception 'Stale sources';end if;
if action='v84_get' then
select coalesce(jsonb_agg(to_jsonb(t) order by id),'[]') into outrows from (
select * from ha8.input84 i where i.id>coalesce((payload->>'after')::bigint,0) and not exists(select from ha8.law84 l where (l.id,l.fp,l.explanation_fp,l.edition)=(i.id,i.fp,i.explanation_fp,version_key)) order by i.id limit 40)t;
return outrows;
elsif action='v84_save' then
if jsonb_array_length(payload->'rows') not between 1 and 40 then raise exception 'Bad batch';end if;
for item in select value from jsonb_array_elements(payload->'rows') loop
if length(item::text)>10000 or not exists(select from ha8.input84 i where i.id=(item->>'id')::bigint and i.fp=item->>'fp' and i.explanation_fp=item->>'explanation_fp') then raise exception 'Stale input';end if;
if coalesce(item->>'state','') not in ('no_source','no_article','candidate','conflict','review','missing_law') or
exists(select from jsonb_array_elements(item->'refs') r where not exists(select from jsonb_array_elements(sources) s where s->>'law'=r->>'law' and s->>'sha'=r->>'sha')) then raise exception 'Bad evidence';end if;
insert into ha8.law84(id,fp,explanation_fp,edition,result) values((item->>'id')::bigint,item->>'fp',item->>'explanation_fp',version_key,item-'id'-'fp'-'explanation_fp') on conflict do nothing;
end loop; return '{"saved":true}'::jsonb;
end if;raise exception 'Bad action';end$$;
revoke all on function game_private.pdf84_rpc(text,jsonb) from public,anon;
grant execute on function game_private.pdf84_rpc(text,jsonb) to authenticated;
do $wrap$ declare src text;begin
select pg_get_functiondef('public.ocr_batch(text,jsonb)'::regprocedure) into src;
if position('pdf84_rpc' in src)=0 then
if position('select case when action' in src)=0 then raise exception 'Unexpected router';end if;
execute replace(src,'select case when action','select case when action in (''v84_sources'',''v84_get'',''v84_save'') then game_private.pdf84_rpc(action,payload) when action');
end if;end$wrap$;
select (select count(*) from ha8.input84) target,count(*) n from game_private.legislation_sources where status='unchanged' and content_hash ~ '^[0-9a-f]{64}$' and last_success_at>now()-interval '48 hours';
create or replace view ha8.current84 as
with sources as (select md5(jsonb_agg(jsonb_build_object('law',law_no,'url',source_url,'sha',content_hash) order by law_no)::text) edition
from game_private.legislation_sources where status='unchanged' and content_hash ~ '^[0-9a-f]{64}$' and last_success_at>now()-interval '48 hours')
select i.id,l.result,l.created,case when l.id is null then 'pending' else l.result->>'state' end state,
coalesce(jsonb_array_length(l.result->'refs'),0)>0 linked
from ha8.input84 i cross join sources s left join ha8.law84 l on (i.id,i.fp,i.explanation_fp,s.edition)=(l.id,l.fp,l.explanation_fp,l.edition);
revoke all on ha8.current84 from public,anon,authenticated;
CREATE OR REPLACE FUNCTION ha8.dashboard(p jsonb)
 RETURNS jsonb
 LANGUAGE sql
 STABLE
 SET search_path TO 'pg_catalog'
AS $function$
with legal as materialized(select id,state,linked,created from ha8.current84),replay as materialized(select * from ha8.audit83),pool as materialized(select s.*,l.state legal_state,l.linked,l.created checked84,a.state,a.hits,t.bucket,r.id is not null repaired from ha8.summary s left join legal l using(id) left join replay a using(id) join ha8.triage81 t using(id) left join ha8.repairs82 r using(id)),
subjects as (select category,count(*) n,count(*)filter(where readable) readable,count(*)filter(where checked_ok) verified,
count(*)filter(where stage=1 and active) ready,count(*)filter(where held) held,count(*)filter(where recovered) recovered,
count(*)filter(where stage in(3,5,6)) errors from pool group by 1 order by 1),
filtered as (select * from pool where (coalesce(p->>'bucket','')='' or bucket=p->>'bucket' or (p->>'bucket'='linked84' and linked) or (p->>'bucket'='risk84' and legal_state='conflict') or (p->>'bucket'='gap84' and legal_state in ('no_source','no_article','missing_law')) or (p->>'bucket'='candidate84' and legal_state='candidate') or (p->>'bucket'='pending84' and legal_state='pending') or (p->>'bucket'='replayed' and state is not null) or (p->>'bucket'='located' and state='location_candidate') or (p->>'bucket'='read83' and hits>0) or (p->>'bucket'='draft' and repaired)) and (coalesce(p->>'stage','')='' or stage::text=p->>'stage')
and (coalesce(p->>'category','')='' or category=p->>'category') and (coalesce(p->>'qid','')='' or id::text=p->>'qid')),
page as (select * from filtered order by id limit 8 offset greatest(0,(p->>'offset')::int)),
items as (select s.id,s.category,s.book,s.page,s.num,s.stage,s.decision,s.region_state,s.reason,s.flags,s.updated,s.bucket,s.legal_state,s.checked84,(select result from ha8.current84 c where c.id=s.id) as legal84,s.state as state83,(select attempt->'results' from ha8.results83 z where z.id=s.id) as readings83,r.draft-'explanation' repair,r.changed, coalesce((select jsonb_agg(jsonb_build_object('k',d.k,'base',ha8.fields81(to_jsonb(q))->d.k,'options',d.options) order by d.k) from ha8.diff81 d where d.id=s.id and (d.variants>1 or d.options->0->'text' is distinct from ha8.fields81(to_jsonb(q))->d.k)),'[]'::jsonb) diff,
e.original-'explanation' old,to_jsonb(q)-'explanation' current,coalesce(f.draft,e.proposal)-'explanation' proposal,
ha8.critical(coalesce(r.draft,e.proposal)) is distinct from ha8.critical(to_jsonb(q)) critical,
(e.regions->'paddle')-'explanation' paddle
from page s join game_private.questions q using(id) join ha8.evidence e using(id) left join ha8.repairs82 r on r.id=s.id and r.initial_fp=game_private.ha_hash(q) left join ha8.format_drafts f on f.id=s.id and s.stage=2)
select jsonb_build_object('total',(select count(*) from filtered),'subjects',(select jsonb_agg(t) from subjects t),
'rows',coalesce((select jsonb_agg(t order by id) from items t),'[]'::jsonb),
'stats',(select jsonb_build_object('total84',count(legal_state),'processed84',count(*) filter(where legal_state<>'pending'),'linked84',count(*)filter(where linked),'risk84',count(*)filter(where legal_state='conflict'),'candidate84',count(*)filter(where legal_state='candidate'),'total83',count(*)filter(where bucket in ('missing','mapping')),'processed83',count(state),'matched83',count(*)filter(where state='match'),'located83',count(*)filter(where state='location_candidate'),'read83',count(*)filter(where hits>0),'repairs',count(*) filter(where repaired),'total',count(*),'active',count(*) filter(where active),'verified',count(*)filter(where checked_ok),
'ready',count(*)filter(where stage=1 and active),'readable',count(*)filter(where readable),'held',count(*)filter(where held),
'region',count(region_state),'attempted',count(*)filter(where attempted),'recovered',count(*)filter(where recovered),'formatted',(select count(*) from ha8.format_drafts),
'errors',count(*)filter(where stage in (3,5,6)),'excluded',count(*)filter(where excluded),'updated',max(updated),'refreshed',max(refreshed)) from pool))
$function$
;
revoke all on function ha8.dashboard(jsonb) from public,anon,authenticated;

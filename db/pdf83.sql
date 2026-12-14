-- PDF 8.3: next-pass evidence. Only immutable locations known to the 8.1 queue.
create table ha8.results83(id bigint primary key references ha8.bank(id),attempt jsonb not null,created timestamptz default now());
revoke all on ha8.results83 from public,anon,authenticated;
create or replace function game_private.pdf83_rpc(action text,payload jsonb) returns jsonb
language plpgsql security definer set search_path=pg_catalog as $$
declare b game_private.ocr6_runs; j jsonb; a jsonb; outrows jsonb; locs jsonb; c jsonb;
begin
if game_private.is_ocr_importer() is not true then raise exception 'Importer required' using errcode='42501';end if;
select * into strict b from game_private.ocr6_runs where run_key='49153242846-1-'||(payload->>'book') and owner_id=auth.uid();
if action='v83_get' then
select coalesce(jsonb_agg(to_jsonb(x) order by x.id),'[]') into outrows from (
select e.id,t.bucket,e.reference->'locations' locations from ha8.bank e join ha8.triage81 t using(id)
where e.baseline=b.id and t.bucket in ('missing','mapping') and e.category<>'Milletlerarası Kamu Hukuku'
and not exists(select from ha8.results83 z where z.id=e.id) order by e.id limit 6)x;
return jsonb_build_object('rows',outrows,'sha',b.file_hash);
elsif action='v83_save' then
j:=payload->'item';
if payload->>'sha' is distinct from b.file_hash or length(j::text)>220000 then raise exception 'Bad edition';end if;
select e.reference->'locations' into strict locs from ha8.bank e join ha8.triage81 t using(id)
where e.baseline=b.id and e.id=(j->>'id')::bigint and t.bucket in ('missing','mapping') and e.category<>'Milletlerarası Kamu Hukuku';
if jsonb_array_length(j->'results') is distinct from jsonb_array_length(locs) or jsonb_array_length(locs)<1 then raise exception 'Incomplete';end if;
for a in select value from jsonb_array_elements(j->'results') loop
if not exists(select from jsonb_array_elements(locs) l where l=a->'location' and l->>'hash'=b.file_hash and l->>'book'=b.book)
or (select count(*) from jsonb_array_elements(j->'results') r where r->'location'=a->'location')<>1
or coalesce(a->>'status','') not in ('candidate','invalid','unreadable','ambiguous','no_chapter','unsafe') then raise exception 'Unmapped';end if;
if a->>'status'='candidate' then
c:=a->'candidate';
if c->'number' is distinct from a->'location'->'number' or c->'source_page' is distinct from a->'location'->'page'
or c->>'book' is distinct from b.book or jsonb_array_length(c->'choices') is distinct from 5
or coalesce(c->>'correct','')!~'^[0-4]$' or coalesce(length(c->>'stem'),0)<15 then raise exception 'Bad reading';end if;
elsif a?'candidate' then raise exception 'Unconfirmed';end if;
end loop;
insert into ha8.results83 values((j->>'id')::bigint,j,now()) on conflict do nothing;
return '{"saved":true}'::jsonb;
end if;raise exception 'Invalid action';end$$;
revoke all on function game_private.pdf83_rpc(text,jsonb) from public,anon;
grant execute on function game_private.pdf83_rpc(text,jsonb) to authenticated;
do $wrap$ declare src text;begin
select pg_get_functiondef('public.ocr_batch(text,jsonb)'::regprocedure) into src;
if position('pdf83_rpc' in src)=0 then
if position('select case when action' in src)=0 then raise exception 'Unexpected router';end if;
execute replace(src,'select case when action','select case when action in (''v83_get'',''v83_save'') then game_private.pdf83_rpc(action,payload) when action');
end if;end$wrap$;
select has_table_privilege('authenticated','ha8.results83','select') player_read,has_function_privilege('anon','game_private.pdf83_rpc(text,jsonb)','execute') anonymous;
create or replace view ha8.audit83 as
with c as (select r.id,r.created,count(*) locations,count(*)filter(where j->>'status'='candidate') hits,
count(*)filter(where j->>'status'='candidate' and ha8.sig(j->'candidate')=ha8.sig(b.original)) exact,
bool_or(j->>'status'='candidate' and j->'candidate'->'correct'<>b.original->'correct') disputed,
bool_or(j->>'status' in ('unsafe','invalid','ambiguous')) risk
from ha8.results83 r join ha8.bank b using(id) cross join lateral jsonb_array_elements(r.attempt->'results') j group by r.id,r.created)
select c.*,case when disputed then 'key_review' when risk then 'risk' when hits=0 then 'unreadable'
when t.bucket='mapping' and exact=1 then 'location_candidate'
when t.bucket='mapping' then 'location_review' when exact=1 then 'match' else 'text_review' end state
from c join ha8.triage81 t using(id);
revoke all on ha8.audit83 from public,anon,authenticated;
CREATE OR REPLACE FUNCTION ha8.dashboard(p jsonb)
 RETURNS jsonb
 LANGUAGE sql
 STABLE
 SET search_path TO 'pg_catalog'
AS $function$
with replay as materialized(select * from ha8.audit83),pool as materialized(select s.*,a.state,a.hits,t.bucket,r.id is not null repaired from ha8.summary s left join replay a using(id) join ha8.triage81 t using(id) left join ha8.repairs82 r using(id)),
subjects as (select category,count(*) n,count(*)filter(where readable) readable,count(*)filter(where checked_ok) verified,
count(*)filter(where stage=1 and active) ready,count(*)filter(where held) held,count(*)filter(where recovered) recovered,
count(*)filter(where stage in(3,5,6)) errors from pool group by 1 order by 1),
filtered as (select * from pool where (coalesce(p->>'bucket','')='' or bucket=p->>'bucket' or (p->>'bucket'='replayed' and state is not null) or (p->>'bucket'='located' and state='location_candidate') or (p->>'bucket'='read83' and hits>0) or (p->>'bucket'='draft' and repaired)) and (coalesce(p->>'stage','')='' or stage::text=p->>'stage')
and (coalesce(p->>'category','')='' or category=p->>'category') and (coalesce(p->>'qid','')='' or id::text=p->>'qid')),
page as (select * from filtered order by id limit 8 offset greatest(0,(p->>'offset')::int)),
items as (select s.id,s.category,s.book,s.page,s.num,s.stage,s.decision,s.region_state,s.reason,s.flags,s.updated,s.bucket,s.state as state83,(select attempt->'results' from ha8.results83 z where z.id=s.id) as readings83,r.draft-'explanation' repair,r.changed, coalesce((select jsonb_agg(jsonb_build_object('k',d.k,'base',ha8.fields81(to_jsonb(q))->d.k,'options',d.options) order by d.k) from ha8.diff81 d where d.id=s.id and (d.variants>1 or d.options->0->'text' is distinct from ha8.fields81(to_jsonb(q))->d.k)),'[]'::jsonb) diff,
e.original-'explanation' old,to_jsonb(q)-'explanation' current,coalesce(f.draft,e.proposal)-'explanation' proposal,
ha8.critical(coalesce(r.draft,e.proposal)) is distinct from ha8.critical(to_jsonb(q)) critical,
(e.regions->'paddle')-'explanation' paddle
from page s join game_private.questions q using(id) join ha8.evidence e using(id) left join ha8.repairs82 r on r.id=s.id and r.initial_fp=game_private.ha_hash(q) left join ha8.format_drafts f on f.id=s.id and s.stage=2)
select jsonb_build_object('total',(select count(*) from filtered),'subjects',(select jsonb_agg(t) from subjects t),
'rows',coalesce((select jsonb_agg(t order by id) from items t),'[]'::jsonb),
'stats',(select jsonb_build_object('total83',count(*)filter(where bucket in ('missing','mapping')),'processed83',count(state),'matched83',count(*)filter(where state='match'),'located83',count(*)filter(where state='location_candidate'),'read83',count(*)filter(where hits>0),'repairs',count(*) filter(where repaired),'total',count(*),'active',count(*) filter(where active),'verified',count(*)filter(where checked_ok),
'ready',count(*)filter(where stage=1 and active),'readable',count(*)filter(where readable),'held',count(*)filter(where held),
'region',count(region_state),'attempted',count(*)filter(where attempted),'recovered',count(*)filter(where recovered),'formatted',(select count(*) from ha8.format_drafts),
'errors',count(*)filter(where stage in (3,5,6)),'excluded',count(*)filter(where excluded),'updated',max(updated),'refreshed',max(refreshed)) from pool))
$function$
;
revoke all on function ha8.dashboard(jsonb) from public,anon,authenticated;

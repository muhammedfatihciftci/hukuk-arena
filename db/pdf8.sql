-- archive
create schema if not exists ha8_archive;
revoke all on schema ha8_archive from public, anon, authenticated;
do $$
declare t text;
begin
foreach t in array array['questions','ha_review','ha_queue','ha_history','ha_policy','question_reports','question_quality_reviews','legislation_question_links'] loop
 if to_regclass('ha8_archive.'||t) is null then
 execute format('create table ha8_archive.%I as table game_private.%I',t,t);
 execute format('revoke all on ha8_archive.%I from public,anon,authenticated',t);
 end if;
end loop;
end$$;
select count(*) n,count(*)filter(where to_jsonb(a)=to_jsonb(q)) same,count(*)filter(where a.question_type='exam' and a.active) act from ha8_archive.questions a full join game_private.questions q using(id);

-- stage
-- Fixed baseline. No updates to game data.
create schema if not exists ha8;
revoke all on schema ha8 from public,anon,authenticated;
create table if not exists ha8.bank as
select q.id,q.category,b.book,b.file_hash,b.id baseline,i.ordinal,i.reference,i.decision,i.candidate,i.differences,
game_private.ha_hash(q) initial_fp,to_jsonb(q) original,
v.decision native_state,v.readings native_data,now() created
from game_private.ocr6_items i join game_private.ocr6_runs b on b.id=i.run_id
join game_private.questions q on q.id=i.question_id
left join game_private.pdf7_runs r on r.baseline_id=b.id
left join game_private.pdf7_items v on v.run_id=r.id and v.ordinal=i.ordinal
where b.run_key like '49153242846-1-%' and q.question_type='exam';
create unique index if not exists bank_id on ha8.bank(id);
create unique index if not exists bank_ref on ha8.bank(baseline,ordinal);
do $$begin if (select count(*) from ha8.bank)<>4446 then raise exception 'Unexpected baseline size';end if;end$$;
create table if not exists ha8.attempt(
 id bigint references ha8.bank(id),version int not null, data jsonb not null,created timestamptz default now(),
 primary key(id,version));
revoke all on all tables in schema ha8 from public,anon,authenticated;
create or replace function ha8.canon(t text) returns text language sql immutable strict set search_path=pg_catalog as $$
 select btrim(regexp_replace(normalize(t,NFC),'[[:space:] ]+',' ','g'))
$$;
create or replace function ha8.sig(c jsonb) returns jsonb language sql immutable strict set search_path=pg_catalog as $$
select jsonb_build_array(ha8.canon(c->>'stem'),(select jsonb_agg(ha8.canon(x) order by i) from jsonb_array_elements_text(c->'choices') with ordinality t(x,i)),c->'correct',ha8.canon(c->>'exam_name'),c->'exam_year')
$$;
create or replace function ha8.critical(c jsonb) returns jsonb language sql immutable strict set search_path=pg_catalog as $$
select jsonb_agg(coalesce((select jsonb_agg(m[1] order by pos) from regexp_matches(val,
'([0-9]+([.,/][0-9]+)*|[%₺]|[[:punct:]]|\m(I{1,3}|IV|VI{0,3}|IX|X)\M|\m(değil\w*|\w*(maz|mez|amaz|emez|mamış|memiş|mayan|meyen|sız|siz|suz|süz)\w*|hariç|ancak|yalnız\w*|istisna\w*|en (az|çok|geç|fazla)|gün\w*|hafta\w*|ay|aylık|yıl\w*|yaş\w*|lira\w*|yüzde\w*|madde\w*|kanun\w*|zorunlu\w*|yetki\w*|zamanaşım\w*|süre\w*|iptal\w*)\M)','gi') with ordinality z(m,pos)),'[]'::jsonb) order by idx)
from jsonb_array_elements_text(jsonb_build_array(c->'stem')||(c->'choices')) with ordinality a(val,idx)
$$;
revoke all on all functions in schema ha8 from public,anon,authenticated;
select decision,count(*) n,count(*)filter(where ha8.sig(candidate)=ha8.sig(original)) exact from ha8.bank group by 1;

-- status
create or replace view ha8.evidence as
select b.*,x.decision region_state,x.readings regions,x.created_at region_time,a.data,a.created last_attempt,
 coalesce(a.data->'readings'->'visual',a.data->'readings'->'enhanced',x.readings->'tesseract',x.readings->'paddle',b.candidate,b.native_data->'pymupdf',b.native_data->'pdfium',b.native_data->'pdfplumber') proposal
from ha8.bank b left join game_private.pdf73_regions x on (x.baseline_id,x.ordinal)=(b.baseline,b.ordinal)
left join ha8.attempt a on a.id=b.id and a.version=800;
create or replace view ha8.status as
with s as materialized (
select e.id,e.category,e.book,e.file_hash,e.reference->>'source_page' page,e.reference->>'number' num,e.decision,e.region_state,
e.proposal,e.data->>'reason' reason,e.data->'flags' flags,greatest(e.created,e.region_time,e.last_attempt) updated,
q.active,h.held,h.issues,e.last_attempt is not null attempted,e.initial_fp=game_private.ha_hash(q) unchanged,
e.category='Milletlerarası Kamu Hukuku' excluded,
exists(select from game_private.question_reports r where r.question_id=e.id and not r.resolved) reported,
coalesce(h.verified>now()-interval '90 days' and h.fp=game_private.ha_hash(q) and h.evidence is not null and not h.held and h.issues='{}',false) checked_ok,
ha8.sig(e.proposal)=ha8.sig(to_jsonb(q)) matches,
e.proposal->'correct' is distinct from to_jsonb(q.correct) key_diff,
coalesce(e.regions->'paddle',e.data->'readings'->'paddle') is not null and
ha8.sig(coalesce(e.regions->'paddle',e.data->'readings'->'paddle'))=ha8.sig(coalesce(e.data->'readings'->'visual',e.data->'readings'->'enhanced',e.regions->'tesseract',e.candidate)) agreement,
e.native_state='conflict' or e.region_state='independent_conflict' or e.data->>'reason'='conflict'
 or (e.candidate is not null and ha8.sig(e.proposal)<>ha8.sig(e.candidate)) conflict,
e.data->>'reason'='invalid' invalid,
e.data->>'reason'='candidate' and e.candidate is null recovered
from ha8.evidence e join game_private.questions q using(id) join game_private.ha_review h using(id))
select s.*,case
when excluded or invalid then 7
when decision='ambiguous' then 5
when reported then 4
when checked_ok and matches and not coalesce(conflict,false) then 1
when proposal is null then 6
when conflict or key_diff then 3
when agreement and matches and cardinality(issues)>0 then 2
when agreement and matches then 4
else 3 end stage from s;
revoke all on ha8.status,ha8.evidence from public,anon,authenticated;
select stage,count(*) n,count(*)filter(where checked_ok) checked,count(*)filter(where matches) matches from ha8.status group by 1;

-- rpc
create or replace function game_private.pdf8_rpc(action text,payload jsonb) returns jsonb
language plpgsql security definer set search_path=pg_catalog as $$
declare b game_private.ocr6_runs; k ha8.bank; item jsonb; rec record; off int; result jsonb;
begin
if game_private.is_ocr_importer() is not true then raise exception 'OCR importer required' using errcode='42501';end if;
select * into strict b from game_private.ocr6_runs where run_key='49153242846-1-'||(payload->>'book') and owner_id=auth.uid();
if action='v8_get' then
off:=greatest(0,coalesce((payload->>'after')::int,0));
with pending as (
select e.id,e.ordinal,e.reference,e.candidate,e.regions,e.native_data,e.region_state,e.decision from ha8.evidence e
where e.baseline=b.id and e.category<>'Milletlerarası Kamu Hukuku' and e.decision<>'ambiguous'
and e.last_attempt is null and e.id>off and (e.decision not in ('agreement') or e.native_state='conflict')
and (e.region_state is not null or (e.decision<>'missing' and not coalesce('correct'=any(e.differences),false)))
and e.region_state is distinct from 'independent_agreement'
order by e.id limit 8)
select coalesce(jsonb_agg(to_jsonb(p) order by id),'[]'::jsonb) into result from pending p;
return jsonb_build_object('rows',result,'sha',b.file_hash);
elsif action='v8_save' then
if payload->>'sha' is distinct from b.file_hash or jsonb_typeof(payload->'rows') is distinct from 'array' or jsonb_array_length(payload->'rows') not between 1 and 8 then raise exception 'Invalid batch';end if;
for item in select value from jsonb_array_elements(payload->'rows') loop
select * into strict k from ha8.bank where baseline=b.id and id=(item->>'id')::bigint and category<>'Milletlerarası Kamu Hukuku' and decision<>'ambiguous';
if length(item::text)>180000 or jsonb_typeof(item->'readings') is distinct from 'object' or coalesce(item->>'reason','') not in ('candidate','conflict','invalid','no_anchor','no_key','no_options','unparsed','unsafe','no_chapter','no_header','no_text','duplicate') then raise exception 'Invalid evidence';end if;
for rec in select * from jsonb_each(item->'readings') loop
if rec.key not in ('visual','enhanced','paddle') or rec.value->>'book' is distinct from b.book
 or rec.value->'number' is distinct from k.reference->'number' or rec.value->'source_page' is distinct from k.reference->'source_page'
 or jsonb_array_length(rec.value->'choices') is distinct from 5 or coalesce(rec.value->>'correct','')!~'^[0-4]$'
 or coalesce(length(rec.value->>'stem'),0)<15 then raise exception 'Invalid source match';end if;
end loop;
insert into ha8.attempt(id,version,data) values(k.id,800,item) on conflict do nothing;
end loop;
return jsonb_build_object('checkpoint',true);
end if;
raise exception 'Invalid operation';end$$;
revoke all on function game_private.pdf8_rpc(text,jsonb) from public,anon;
grant execute on function game_private.pdf8_rpc(text,jsonb) to authenticated;
do $outer$ declare src text;begin
select pg_get_functiondef('public.ocr_batch(text,jsonb)'::regprocedure) into src;
if position('pdf8_rpc' in src)=0 then
if position('select case when action' in src)=0 then raise exception 'Wrapper changed';end if;
execute replace(src,'select case when action','select case when action in (''v8_get'',''v8_save'') then game_private.pdf8_rpc(action,payload) when action');
end if;end$outer$;
select has_table_privilege('authenticated','ha8.bank','select') player_access,has_table_privilege('anon','ha8.attempt','insert') anon_write;

-- release
-- Exact content only. Canonical spacing/NFC in the private staging bank.
create table if not exists ha8.format_drafts(
id bigint primary key references ha8.bank(id),draft jsonb not null,source_sha text not null,
created timestamptz default now());
revoke all on ha8.format_drafts from public,anon,authenticated;
insert into ha8.format_drafts(id,draft,source_sha)
select id,original||jsonb_build_object('stem',ha8.canon(candidate->>'stem'),'exam_name',ha8.canon(candidate->>'exam_name'),
 'choices',(ha8.sig(candidate)->1),'active',false),file_hash
from ha8.bank where decision='agreement' and ha8.sig(candidate)=ha8.sig(original)
and category<>'Milletlerarası Kamu Hukuku' and reference->>'mapping'='unique'
and (original->>'stem'<>ha8.canon(candidate->>'stem') or original->'choices'<>ha8.sig(candidate)->1 or original->>'exam_name'<>ha8.canon(candidate->>'exam_name'))
on conflict do nothing;
do $$begin
if exists(select from ha8.format_drafts d join ha8.bank b using(id) where ha8.sig(d.draft) is distinct from ha8.sig(b.original)
 or ha8.sig(d.draft) is distinct from ha8.sig(b.candidate) or d.draft->'correct'<>b.original->'correct'
 or jsonb_array_length(d.draft->'choices')<>5 or (d.draft->>'active')::boolean or d.source_sha<>b.file_hash)
then raise exception 'Invalid staging repair';end if;
end$$;
create or replace view ha8.release_check as
with valid as (
select b.id, q.category, q.active,ha8.canon(q.stem) body,q.choices, s.stage
from ha8.status s join ha8.bank b using(id) join game_private.questions q using(id)
join game_private.ha_queue h using(id)
where s.stage=1 and s.checked_ok and not s.excluded and not s.reported and not h.duplicate and h.base=60
and q.question_type='exam' and q.category=b.category and q.source_page=(b.reference->>'source_page')::integer
and q.correct between 0 and 4 and jsonb_array_length(q.choices)=5
and (select count(distinct lower(ha8.canon(x))) from jsonb_array_elements_text(q.choices) x where length(ha8.canon(x))>0)=5
and s.matches and not s.key_diff and b.reference->>'mapping'='unique')
select id,category,active,count(*) over(partition by body,choices)=1 unique_content from valid;
revoke all on ha8.release_check from public,anon,authenticated;
select (select count(*) from ha8.format_drafts) draft_count,count(*)filter(where unique_content) qualified,
count(*)filter(where active and unique_content) active_qualified from ha8.release_check;

-- monitor
create or replace view ha8.status as
with s as materialized (
select e.id,e.category,e.book,e.file_hash,e.reference->>'source_page' page,e.reference->>'number' num,e.decision,e.region_state,
e.proposal,e.data->>'reason' reason,e.data->'flags' flags,greatest(e.created,e.region_time,e.last_attempt) updated,
q.active,h.held,h.issues,e.last_attempt is not null attempted,e.initial_fp=game_private.ha_hash(q) unchanged,
e.category='Milletlerarası Kamu Hukuku' excluded,
exists(select from game_private.question_reports r where r.question_id=e.id and not r.resolved) reported,
coalesce(h.verified>now()-interval '90 days' and h.fp=game_private.ha_hash(q) and h.evidence is not null and not h.held and h.issues='{}',false) checked_ok,
ha8.sig(e.proposal)=ha8.sig(to_jsonb(q)) matches,
e.proposal->'correct' is distinct from to_jsonb(q.correct) key_diff,
coalesce(e.regions->'paddle',e.data->'readings'->'paddle') is not null and
ha8.sig(coalesce(e.regions->'paddle',e.data->'readings'->'paddle'))=ha8.sig(coalesce(e.data->'readings'->'visual',e.data->'readings'->'enhanced',e.regions->'tesseract',e.candidate)) agreement,
e.native_state='conflict' or e.region_state='independent_conflict' or e.data->>'reason'='conflict'
 or (e.candidate is not null and ha8.sig(e.proposal)<>ha8.sig(e.candidate)) conflict,
e.data->>'reason'='invalid' invalid,
e.data->>'reason'='candidate' and e.candidate is null recovered
from ha8.evidence e join game_private.questions q using(id) join game_private.ha_review h using(id))
select s.*,case
when excluded or invalid then 7
when decision='ambiguous' then 5
when reported then 4
when checked_ok and matches and not coalesce(conflict,false) then 1
when proposal is null then 6
when conflict or key_diff then 3
when matches and exists(select from ha8.format_drafts d where d.id=s.id) then 2
when matches then 4
else 3 end stage from s;
revoke all on ha8.status,ha8.evidence from public,anon,authenticated;
select stage,count(*) n,count(*)filter(where checked_ok) checked,count(*)filter(where matches) matches from ha8.status group by 1;


-- cache
-- Dashboard only. Publication checks never use the cache.
create materialized view if not exists ha8.summary as
select id,category,book,page,num,stage,decision,region_state,reason,flags,updated,active,held,checked_ok,excluded,attempted,recovered,proposal is not null readable,now() refreshed from ha8.status;
create unique index if not exists summary_id on ha8.summary(id);
revoke all on ha8.summary from public,anon,authenticated;
select cron.schedule('ha8-panel','*/15 * * * *','refresh materialized view concurrently ha8.summary');
create or replace function ha8.dashboard(p jsonb) returns jsonb language sql stable set search_path=pg_catalog as $$
with pool as materialized(select * from ha8.summary),
subjects as (select category,count(*) n,count(*)filter(where readable) readable,count(*)filter(where checked_ok) verified,
count(*)filter(where stage=1 and active) ready,count(*)filter(where held) held,count(*)filter(where recovered) recovered,
count(*)filter(where stage in(3,5,6)) errors from pool group by 1 order by 1),
filtered as (select * from pool where (coalesce(p->>'stage','')='' or stage::text=p->>'stage')
and (coalesce(p->>'category','')='' or category=p->>'category') and (coalesce(p->>'qid','')='' or id::text=p->>'qid')),
page as (select * from filtered order by id limit 8 offset greatest(0,(p->>'offset')::int)),
items as (select s.id,s.category,s.book,s.page,s.num,s.stage,s.decision,s.region_state,s.reason,s.flags,s.updated,
e.original-'explanation' old,to_jsonb(q)-'explanation' current,coalesce(f.draft,e.proposal)-'explanation' proposal,
ha8.critical(e.proposal) is distinct from ha8.critical(to_jsonb(q)) critical,
(e.regions->'paddle')-'explanation' paddle
from page s join game_private.questions q using(id) join ha8.evidence e using(id) left join ha8.format_drafts f on f.id=s.id and s.stage=2)
select jsonb_build_object('total',(select count(*) from filtered),'subjects',(select jsonb_agg(t) from subjects t),
'rows',coalesce((select jsonb_agg(t order by id) from items t),'[]'::jsonb),
'stats',(select jsonb_build_object('total',count(*),'active',count(*) filter(where active),'verified',count(*)filter(where checked_ok),
'ready',count(*)filter(where stage=1 and active),'readable',count(*)filter(where readable),'held',count(*)filter(where held),
'region',count(region_state),'attempted',count(*)filter(where attempted),'recovered',count(*)filter(where recovered),'formatted',(select count(*) from ha8.format_drafts),
'errors',count(*)filter(where stage in (3,5,6)),'excluded',count(*)filter(where excluded),'updated',max(updated),'refreshed',max(refreshed)) from pool))
$$;
revoke all on function ha8.dashboard(jsonb) from public,anon,authenticated;
do $wrap$ declare src text;begin
select pg_get_functiondef('game_private.ha_admin(jsonb)'::regprocedure) into src;
if position('ha8.dashboard' in src)=0 then
if position('if op=''list'' then' in src)<position('Yönetici yetkisi gerekli' in src) or position('Yönetici yetkisi gerekli' in src)=0 then raise exception 'Admin guard changed';end if;
execute replace(src,'if op=''list'' then','if op=''pdf8'' then return ha8.dashboard(p); end if; if op=''list'' then');
end if;end$wrap$;
select d->'stats' stats,jsonb_array_length(d->'rows') rows from (select ha8.dashboard('{}') d) x;

-- gate
-- No implicit grant to the worker. The owner can call this function only after review.
create or replace function ha8.cutover() returns int language plpgsql security invoker set search_path=pg_catalog as $$
declare ready_count int;
begin
perform pg_advisory_xact_lock(hashtext('ha8.cutover'));
if (select count(*) from ha8_archive.questions where question_type='exam')<>4446
or (select count(*) from ha8.bank)<>4446
or exists(select id from ha8.bank except select id from ha8_archive.questions where question_type='exam')
or exists(select from ha8_archive.questions a where to_jsonb(jsonb_populate_record(null::game_private.questions,to_jsonb(a)))<>to_jsonb(a)) then
raise exception 'Invalid archive'; end if;
if (select count(*) from ha8.release_check where unique_content)<4002 then
raise exception 'Release threshold not met';end if;
lock table game_private.questions,game_private.ha_review,game_private.question_reports in share row exclusive mode;
lock table ha8.attempt,game_private.pdf73_regions in share mode;
create temporary table ha8_certified on commit drop as select * from ha8.release_check where unique_content;
select count(*) into ready_count from pg_temp.ha8_certified;
if ready_count<4002 then raise exception 'Release changed';end if;
perform set_config('ha.reason','PDF Engine 8.0 · kaynak ve hukuk kontrolü tamamlanan banka',true);
update game_private.questions q set active=exists(select 1 from pg_temp.ha8_certified c where c.id=q.id)
where q.question_type='exam' and exists(select from ha8.bank b where b.id=q.id)
and q.active is distinct from exists(select 1 from pg_temp.ha8_certified c where c.id=q.id);
if (select count(*) from ha8.release_check where active and unique_content)<>ready_count then raise exception 'Inconsistent activation';end if;
return ready_count;
end$$;
revoke all on function ha8.cutover() from public,anon,authenticated;
do $$ begin
if (select count(*) from ha8.release_check where unique_content)<4002 then
 begin
 perform ha8.cutover();
 raise exception 'Gate bypassed';
 exception when raise_exception then
 if sqlerrm<>'Release threshold not met' then raise;end if;
 end;
end if;
end $$;
select has_function_privilege('authenticated','ha8.cutover()','execute') player_cutover;
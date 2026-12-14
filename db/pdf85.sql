-- Live eligibility follows the existing quality rule and excludes conflicting or stale evidence.
create or replace view ha8.checked85 as  WITH s AS NOT MATERIALIZED (
         SELECT e.id,
            e.category,
            e.book,
            e.file_hash,
            (e.reference ->> 'source_page'::text) AS page,
            (e.reference ->> 'number'::text) AS num,
            e.decision,
            e.region_state,
            e.proposal,
            (e.data ->> 'reason'::text) AS reason,
            (e.data -> 'flags'::text) AS flags,
            GREATEST(e.created, e.region_time, e.last_attempt) AS updated,
            q.active,
            h.held,
            h.issues,
            (e.last_attempt IS NOT NULL) AS attempted,
            (e.initial_fp = game_private.ha_hash(q.*)) AS unchanged,
            (e.category = 'Milletlerarası Kamu Hukuku'::text) AS excluded,
            (EXISTS ( SELECT
                   FROM game_private.question_reports r
                  WHERE ((r.question_id = e.id) AND (NOT r.resolved)))) AS reported,
            COALESCE(((h.verified > (now() - '90 days'::interval)) AND (h.fp = game_private.ha_hash(q.*)) AND (h.evidence IS NOT NULL) AND (NOT h.held) AND (h.issues = '{}'::text[])), false) AS checked_ok,
            (ha8.sig(e.proposal) = ha8.sig(to_jsonb(q.*))) AS matches,
            ((e.proposal -> 'correct'::text) IS DISTINCT FROM to_jsonb(q.correct)) AS key_diff,
            ((COALESCE((e.regions -> 'paddle'::text), ((e.data -> 'readings'::text) -> 'paddle'::text)) IS NOT NULL) AND (ha8.sig(COALESCE((e.regions -> 'paddle'::text), ((e.data -> 'readings'::text) -> 'paddle'::text))) = ha8.sig(COALESCE(((e.data -> 'readings'::text) -> 'visual'::text), ((e.data -> 'readings'::text) -> 'enhanced'::text), (e.regions -> 'tesseract'::text), e.candidate)))) AS agreement,
            ((e.native_state = 'conflict'::text) OR (e.region_state = 'independent_conflict'::text) OR ((e.data ->> 'reason'::text) = 'conflict'::text) OR ((e.candidate IS NOT NULL) AND (ha8.sig(e.proposal) <> ha8.sig(e.candidate)))) AS conflict,
            ((e.data ->> 'reason'::text) = 'invalid'::text) AS invalid,
            (((e.data ->> 'reason'::text) = 'candidate'::text) AND (e.candidate IS NULL)) AS recovered
           FROM ((ha8.evidence e
             JOIN game_private.questions q USING (id))
             JOIN game_private.ha_review h USING (id)) WHERE h.verified IS NOT NULL
        )
 SELECT id,
    category,
    book,
    file_hash,
    page,
    num,
    decision,
    region_state,
    proposal,
    reason,
    flags,
    updated,
    active,
    held,
    issues,
    attempted,
    unchanged,
    excluded,
    reported,
    checked_ok,
    matches,
    key_diff,
    agreement,
    conflict,
    invalid,
    recovered,
        CASE
            WHEN (excluded OR invalid) THEN 7
            WHEN (decision = 'ambiguous'::text) THEN 5
            WHEN reported THEN 4
            WHEN (checked_ok AND matches AND (NOT COALESCE(conflict, false))) THEN 1
            WHEN (proposal IS NULL) THEN 6
            WHEN (conflict OR key_diff) THEN 3
            WHEN (matches AND (EXISTS ( SELECT
               FROM ha8.format_drafts d
              WHERE (d.id = s.id)))) THEN 2
            WHEN matches THEN 4
            ELSE 3
        END AS stage
   FROM s;
create or replace view ha8.base85 as  WITH valid AS (
         SELECT b.id,
            q.category,
            q.active,
            ha8.canon(q.stem) AS body,
            q.choices,
            s.stage
           FROM (((ha8.checked85 s
             JOIN ha8.bank b USING (id))
             JOIN game_private.questions q USING (id))
             JOIN game_private.ha_queue h USING (id))
          WHERE ((s.stage = 1) AND s.checked_ok AND (NOT s.excluded) AND (NOT s.reported) AND (NOT h.duplicate) AND (h.base = 60) AND (q.question_type = 'exam'::text) AND (q.category = b.category) AND (q.source_page = ((b.reference ->> 'source_page'::text))::integer) AND ((q.correct >= 0) AND (q.correct <= 4)) AND (jsonb_array_length(q.choices) = 5) AND (( SELECT count(DISTINCT lower(ha8.canon(x.value))) AS count
                   FROM jsonb_array_elements_text(q.choices) x(value)
                  WHERE (length(ha8.canon(x.value)) > 0)) = 5) AND s.matches AND (NOT s.key_diff) AND ((b.reference ->> 'mapping'::text) = 'unique'::text))
        )
 SELECT id,
    category,
    active,
    (count(*) OVER (PARTITION BY body, choices) = 1) AS unique_content
   FROM valid;
create or replace view ha8.eligible85 as
select v.id,v.category,q.active,game_private.ha_hash(q) fp
from ha8.base85 v join game_private.questions q using(id) join ha8.triage81 t using(id)
join ha8.current84 l using(id) left join ha8.audit83 a using(id)
join game_private.ha_review h using(id)
where v.unique_content and t.bucket not in ('answer','mapping','excluded') and not t.key_diff
and coalesce(a.state,'') not in ('key_review','risk','location_review')
and l.state not in ('pending','conflict','missing_law')
and h.verified>clock_timestamp()-interval '90 days' and length(trim(h.evidence))>=12
and not exists(select from game_private.legislation_sources src where
src.status is distinct from 'unchanged' or src.last_success_at is null or src.last_success_at<now()-interval '48 hours');
revoke all on ha8.checked85,ha8.base85,ha8.eligible85 from public,anon,authenticated;
select id,category,active from ha8.eligible85;
create table ha8.release85(
 seq bigint generated always as identity primary key, created timestamptz default now(),
 total int check(total>=4002), rolled_back timestamptz);
create table ha8.snapshot85(
 seq bigint references ha8.release85, id bigint, prior jsonb not null, certified boolean not null,
 primary key(seq,id));
revoke all on ha8.release85,ha8.snapshot85 from public,anon,authenticated;
create or replace function ha8.cutover() returns integer language plpgsql security invoker set search_path=pg_catalog as $$
declare n int; batch bigint;
begin
perform pg_advisory_xact_lock(hashtext('ha8.cutover'));
if (select count(*) from ha8.eligible85)<4002 then raise exception 'Release threshold not met';end if;
lock table game_private.questions,game_private.ha_review,game_private.question_reports in share row exclusive mode;
lock table game_private.legislation_sources,ha8.law84,ha8.results83,ha8.attempt,game_private.pdf73_regions,ha8.bank,ha8_archive.questions in share mode;
if (select count(*) from ha8.bank)<>4446 or
 (select count(*) from ha8_archive.questions where question_type='exam')<>4446 or
 (select count(*) from game_private.questions where question_type='exam')<>4446 or
 exists(select from ha8.bank b left join ha8_archive.questions a using(id) left join game_private.questions q using(id)
 where a.question_type is distinct from 'exam' or q.question_type is distinct from 'exam' or b.initial_fp is distinct from md5((to_jsonb(a)-'active')::text)
 or to_jsonb(jsonb_populate_record(null::game_private.questions,to_jsonb(a))) is distinct from to_jsonb(a))
 then raise exception 'Invalid archive or inventory';end if;
create temporary table certified85 on commit drop as
select e.* from ha8.eligible85 e join ha8.release_check c using(id) where c.unique_content;
select count(distinct id) into n from pg_temp.certified85;
if n<4002 then raise exception 'Release threshold not met';end if;
insert into ha8.release85(total) values(n) returning seq into batch;
insert into ha8.snapshot85 select batch,q.id,to_jsonb(q),c.id is not null
 from game_private.questions q join ha8.bank b using(id) left join pg_temp.certified85 c using(id) where q.question_type='exam';
if (select count(*) from ha8.snapshot85 where seq=batch)<>4446 then raise exception 'Incomplete snapshot';end if;
perform set_config('ha.reason','PDF 8.5 release '||batch,true);
update game_private.questions q set active=s.certified from ha8.snapshot85 s
where s.seq=batch and s.id=q.id and q.question_type='exam' and q.active is distinct from s.certified;
if (select count(*) from game_private.questions where active and question_type='exam')<>n
or exists(select from ha8.snapshot85 s join game_private.questions q using(id) left join ha8.eligible85 v using(id)
where s.seq=batch and ((s.prior-'active') is distinct from (to_jsonb(q)-'active') or q.active is distinct from s.certified or (q.active and v.id is null)))
then raise exception 'Release verification failed';end if;
return n;
end$$;
create or replace function ha8.rollback85(batch bigint) returns int language plpgsql security invoker set search_path=pg_catalog as $$
declare n int;begin
perform pg_advisory_xact_lock(hashtext('ha8.cutover'));
if batch is null or batch is distinct from (select max(seq) from ha8.release85)
or not exists(select from ha8.release85 where seq=batch and rolled_back is null)
or (select count(*) from ha8.snapshot85 where seq=batch)<>4446 then raise exception 'Invalid release';end if;
lock table game_private.questions,game_private.ha_review,game_private.question_reports in share row exclusive mode;
lock table game_private.legislation_sources,ha8.law84,ha8.results83,ha8.attempt,game_private.pdf73_regions in share mode;
if exists(select from ha8.snapshot85 s left join game_private.questions q using(id)
where s.seq=batch and (q.question_type is distinct from 'exam' or q.active is distinct from s.certified or (to_jsonb(q)-'active') is distinct from (s.prior-'active'))) then raise exception 'Later edits detected';end if;
perform set_config('ha.reason','PDF 8.5 safe rollback '||batch,true);
-- Only return previously active records that remain qualified. Never restore revoked evidence.
with eligible as materialized(select id from ha8.eligible85)
update game_private.questions q set active=((s.prior->>'active')::boolean and e.id is not null)
from ha8.snapshot85 s left join eligible e using(id) where s.seq=batch and q.id=s.id and q.question_type='exam'
and q.active is distinct from ((s.prior->>'active')::boolean and e.id is not null);
get diagnostics n=row_count;
if exists(select from ha8.snapshot85 s join game_private.questions q using(id) left join ha8.eligible85 e using(id)
where s.seq=batch and (q.active is distinct from ((s.prior->>'active')::boolean and e.id is not null)
or (to_jsonb(q)-'active') is distinct from (s.prior-'active'))) then raise exception 'Rollback verification failed';end if;
update ha8.release85 set rolled_back=now() where seq=batch;
return n;
end$$;
revoke all on function ha8.cutover(),ha8.rollback85(bigint) from public,anon,authenticated;
CREATE OR REPLACE FUNCTION ha8.dashboard(p jsonb)
 RETURNS jsonb
 LANGUAGE sql
 STABLE
 SET search_path TO 'pg_catalog'
AS $function$
with eligible as materialized(select * from ha8.eligible85), legal as materialized(select id,state,linked,created from ha8.current84),replay as materialized(select * from ha8.audit83),pool as materialized(select s.*,v.id is not null qualified,v.active as live85,l.state legal_state,l.linked,l.created checked84,a.state,a.hits,t.bucket,r.id is not null repaired from ha8.summary s left join eligible v using(id) left join legal l using(id) left join replay a using(id) join ha8.triage81 t using(id) left join ha8.repairs82 r using(id)),
subjects as (select category,count(*) n,count(*)filter(where readable) readable,count(*)filter(where checked_ok) verified,
count(*)filter(where qualified and live85) ready,count(*)filter(where held) held,count(*)filter(where recovered) recovered,
count(*)filter(where stage in(3,5,6)) errors from pool group by 1 order by 1),
filtered as (select * from pool where (coalesce(p->>'bucket','')='' or bucket=p->>'bucket' or (p->>'bucket'='eligible85' and qualified) or (p->>'bucket'='blocked85' and not qualified and not excluded) or (p->>'bucket'='active85' and active and not qualified) or (p->>'bucket'='linked84' and linked) or (p->>'bucket'='risk84' and legal_state='conflict') or (p->>'bucket'='gap84' and legal_state in ('no_source','no_article','missing_law')) or (p->>'bucket'='candidate84' and legal_state='candidate') or (p->>'bucket'='pending84' and legal_state='pending') or (p->>'bucket'='replayed' and state is not null) or (p->>'bucket'='located' and state='location_candidate') or (p->>'bucket'='read83' and hits>0) or (p->>'bucket'='draft' and repaired)) and (coalesce(p->>'stage','')='' or stage::text=p->>'stage')
and (coalesce(p->>'category','')='' or category=p->>'category') and (coalesce(p->>'qid','')='' or id::text=p->>'qid')),
page as (select * from filtered order by id limit 8 offset greatest(0,(p->>'offset')::int)),
items as (select s.id,s.qualified,s.category,s.book,s.page,s.num,s.stage,s.decision,s.region_state,s.reason,s.flags,s.updated,s.bucket,s.legal_state,s.checked84,(select result from ha8.current84 c where c.id=s.id) as legal84,s.state as state83,(select attempt->'results' from ha8.results83 z where z.id=s.id) as readings83,r.draft-'explanation' repair,r.changed, coalesce((select jsonb_agg(jsonb_build_object('k',d.k,'base',ha8.fields81(to_jsonb(q))->d.k,'options',d.options) order by d.k) from ha8.diff81 d where d.id=s.id and (d.variants>1 or d.options->0->'text' is distinct from ha8.fields81(to_jsonb(q))->d.k)),'[]'::jsonb) diff,
e.original-'explanation' old,to_jsonb(q)-'explanation' current,coalesce(f.draft,e.proposal)-'explanation' proposal,
ha8.critical(coalesce(r.draft,e.proposal)) is distinct from ha8.critical(to_jsonb(q)) critical,
(e.regions->'paddle')-'explanation' paddle
from page s join game_private.questions q using(id) join ha8.evidence e using(id) left join ha8.repairs82 r on r.id=s.id and r.initial_fp=game_private.ha_hash(q) left join ha8.format_drafts f on f.id=s.id and s.stage=2)
select jsonb_build_object('total',(select count(*) from filtered),'subjects',(select jsonb_agg(t) from subjects t),
'rows',coalesce((select jsonb_agg(t order by id) from items t),'[]'::jsonb),
'stats',(select jsonb_build_object('eligible85',count(*)filter(where qualified),'gap85',greatest(0,4002-count(*)filter(where qualified)),'active85',count(*)filter(where active and not qualified),'release85',(select max(created) from ha8.release85 where rolled_back is null),'total84',count(legal_state),'processed84',count(*) filter(where legal_state<>'pending'),'linked84',count(*)filter(where linked),'risk84',count(*)filter(where legal_state='conflict'),'candidate84',count(*)filter(where legal_state='candidate'),'total83',count(*)filter(where bucket in ('missing','mapping')),'processed83',count(state),'matched83',count(*)filter(where state='match'),'located83',count(*)filter(where state='location_candidate'),'read83',count(*)filter(where hits>0),'repairs',count(*) filter(where repaired),'total',count(*),'active',count(*) filter(where active),'verified',count(*)filter(where checked_ok),
'ready',count(*)filter(where qualified and live85),'readable',count(*)filter(where readable),'held',count(*)filter(where held),
'region',count(region_state),'attempted',count(*)filter(where attempted),'recovered',count(*)filter(where recovered),'formatted',(select count(*) from ha8.format_drafts),
'errors',count(*)filter(where stage in (3,5,6)),'excluded',count(*)filter(where excluded),'updated',max(updated),'refreshed',max(refreshed)) from pool))
$function$
;
revoke all on function ha8.dashboard(jsonb) from public,anon,authenticated;

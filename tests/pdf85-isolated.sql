-- Run in a new isolated database only.
create schema game_private; create schema ha8; create schema ha8_archive;
create role anon; create role authenticated;
create table game_private.questions(id bigint primary key,question_type text,active boolean,stem text);
insert into game_private.questions select i,case when i<=4446 then 'exam' else 'true_false' end, i<=10 or i>4446, 'sample '||i from generate_series(1,4966)i;
create table ha8_archive.questions as table game_private.questions;
create table ha8.bank as select id, md5((to_jsonb(q)-'active')::text) initial_fp from game_private.questions q where question_type='exam';
create table game_private.ha_review(i int);create table game_private.question_reports(i int);
create table game_private.legislation_sources(i int);create table game_private.pdf73_regions(i int);
create table ha8.law84(i int);create table ha8.results83(i int);create table ha8.attempt(i int);
create table ha8.eligible85 as select id from ha8.bank where id<=4001;
create view ha8.release_check as select id,true unique_content from ha8.bank;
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
do $$ declare k bigint;begin
begin perform ha8.cutover(); raise exception 'accepted 4001'; exception when raise_exception then if sqlerrm<>'Release threshold not met' then raise;end if;end;
insert into ha8.eligible85 values(4002);
update ha8_archive.questions set stem='corrupt' where id=1;
begin perform ha8.cutover(); raise exception 'bad archive passed'; exception when raise_exception then if sqlerrm<>'Invalid archive or inventory' then raise;end if;end;
update ha8_archive.questions set stem='sample 1' where id=1;
if ha8.cutover()<>4002 then raise exception 'cutover';end if;
select max(seq) into k from ha8.release85;
if (select count(*) from game_private.questions where active)<>4522 then raise exception 'mixed';end if;
update game_private.questions set stem='new edit' where id=1;
begin perform ha8.rollback85(k); raise exception 'overwrite'; exception when raise_exception then if sqlerrm<>'Later edits detected' then raise;end if;end;
update game_private.questions set stem='sample 1' where id=1;
if ha8.rollback85(k)<>3992 then raise exception 'wrong size';end if;
if exists(select from game_private.questions q full join ha8_archive.questions a using(id) where to_jsonb(q) is distinct from to_jsonb(a)) then raise exception 'bad rollback';end if;
begin perform ha8.rollback85(k); raise exception 'double rollback';exception when raise_exception then if sqlerrm<>'Invalid release' then raise;end if;end;
end$$;
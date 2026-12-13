-- One-time migration for the pre-3.0 game_private schema after taking a backup.
-- Run in a transaction. No question content or player records are distributed.
begin;
set local search_path=game_private,pg_catalog;
create function ha_hash(q questions) returns text language sql immutable as $$ select md5((to_jsonb(q)-'active')::text) $$;
create table ha_review(id bigint primary key references questions(id),fp text not null,issues text[],base int,checked timestamptz default now(),verified timestamptz,reviewer uuid,evidence text,held boolean default true,normalized text);
create index ha_norm on ha_review(normalized);
create table ha_history(seq bigint generated always as identity primary key,id bigint,prior jsonb,current_row jsonb,actor uuid,reason text,ts timestamptz default now());
create function ha_scan(q questions) returns void language plpgsql set search_path=game_private,pg_catalog as $$
declare f text[]:='{}';s int:=60;dy boolean:=q.question_type='true_false'; c text; n int:=case when dy then 2 else 5 end;begin
if length(trim(coalesce(q.stem,'')))<20 or (not dy and q.stem !~ '\?') or q.stem ~ '\?.{5,}\?' then f:=f||array['Kök'];s:=s-20;end if;
if jsonb_array_length(q.choices)<>n or (select count(distinct lower(trim(value))) from jsonb_array_elements_text(q.choices))<>n or exists(select from jsonb_array_elements_text(q.choices) where trim(value) ~* '^(|yalnız[!.,]?|[il|]+ve[il|]+|veli|[.-]+)$' or value ~ '[|�]' or (value ~* '^yalnız ' and value !~ '^Yalnız (I{1,3}|IV|V)$' and length(value)<13)) or (dy and (q.choices<>'["Doğru","Yanlış"]' or position('?' in q.stem)>0)) then f:=f||array['Şık/ifade'];s:=s-20;end if;
if q.correct is null or q.correct not between 0 and n-1 then f:=f||array['Anahtar'];end if;
if q.stem||q.choices::text ~ '[|�€©]|[[:alpha:]]{30}|[a-zçğıöşü]{3}[A-ZÇĞİÖŞÜ][a-zçğıöşü]{2}|[[:alpha:]]{3}- [[:lower:]]{2}|(Lilvetli|Ivell|I veli|Yalnız ill|[İl]l\.)' or q.stem ~* '(cevap anahtarı|doğru cevap|sayfa [0-9]|müessir|çözüm:)' then f:=f||array['OCR'];s:=s-10;end if;
if not dy and q.stem ~* '(yukarıdaki|öncül|ifadelerinden)' and q.choices::text ~* 'yalnız' and q.stem !~ 'II[.)-]' then f:=f||array['Öncül'];s:=least(s,39);end if;
if coalesce(trim(q.category),'')='' or coalesce(trim(q.topic),'')='' or coalesce(trim(q.source),'')='' or (not dy and (coalesce(q.exam_year,0) not between 1900 and extract(year from now()) or coalesce(q.source_page,0)<1 or coalesce(trim(q.exam_name),'')='')) then f:=f||array['Kaynak'];s:=s-10;end if;
if exists(select from legislation_question_links where question_id=q.id and review_state='changed') then f:=f||array['Mevzuat değişimi'];end if;
insert into ha_review(id,fp,issues,base,normalized) values(q.id,ha_hash(q),f,greatest(0,s),md5(regexp_replace(lower(q.stem),'[^[:alnum:]]','','g')))
on conflict(id) do update set fp=excluded.fp,issues=excluded.issues,base=excluded.base,normalized=excluded.normalized,checked=now(),verified=null,evidence=null,reviewer=null,held=true;
end$$;
select count(ha_scan(q)) from questions q;
select active,count(*) n,count(*) filter(where 'Şık/ifade'=any(issues)) bad,count(*) filter(where 'OCR'=any(issues)) ocr,count(*) filter(where issues<>'{}') flags,count(*)-count(distinct normalized) extra from questions join ha_review using(id) group by active;
set local search_path=game_private,pg_catalog;
create table ha_policy(strict_mode boolean not null);
insert into ha_policy values(true);update ha_review set held=false where id in(select id from questions where active);
create function ha_guard() returns trigger language plpgsql set search_path=game_private,pg_catalog as $$
declare changed boolean:=tg_op='INSERT' or ha_hash(new)<>ha_hash(old);begin
if changed then new.active:=false;
elsif new.active and not old.active and not exists(select from ha_review where id=new.id and not held and verified>now()-interval '90 days' and fp=ha_hash(new) and issues='{}' and evidence is not null) then raise exception 'Önce Soru Kalite Merkezi üzerinden kaynak, cevap ve hukuk doğrulaması yapın.';end if;
return new;end$$;
create trigger zz_ha_guard before insert or update on questions for each row execute function ha_guard();
create function ha_track() returns trigger language plpgsql set search_path=game_private,pg_catalog as $$
begin
if tg_op='INSERT' or ha_hash(new)<>ha_hash(old) then perform ha_scan(new);end if;
if new is distinct from old then
insert into ha_history(id,prior,current_row,actor,reason) values(new.id,to_jsonb(old),to_jsonb(new),auth.uid(),coalesce(nullif(current_setting('ha.reason',true),''),case when tg_op='INSERT' then 'Yeni taslak' when ha_hash(new)<>ha_hash(old) then 'İçerik değişti, onay sıfırlandı' else 'Yayın durumu değişti' end));end if; return new;end$$;
create trigger ha_track after insert or update on questions for each row execute function ha_track();
create function ha_report() returns trigger language plpgsql set search_path=game_private,pg_catalog as $$
begin
perform pg_advisory_xact_lock(hashtextextended(new.player::text||':'||new.question_id,0));
if exists(select from question_reports where player=new.player and question_id=new.question_id and not resolved) then raise exception 'Bu soru için açık bildiriminiz var.';end if;return new;end$$;
create trigger ha_report before insert on question_reports for each row execute function ha_report();
create index ha_open on question_reports(question_id,player) where not resolved;
create view ha_queue as
select q.id,q.category,q.topic,q.question_type,q.exam_year,q.source,q.active,r.*,coalesce(n,0) reports,dups>1 duplicate,case when verified>now()-interval '90 days' then base+40 else base end score from questions q join (select id as qid,fp,issues,base,checked,verified,reviewer,evidence,held,count(*) over(partition by normalized) dups from ha_review)r on q.id=qid left join (select question_id,count(distinct player)n from question_reports where not resolved group by 1)x on x.question_id=q.id;
create function ha_tick() returns int language plpgsql set search_path=game_private,pg_catalog as $$
declare n int;begin
perform set_config('ha.reason','Kalite denetimi / süre veya risk',true);
update questions set active=false where id in(select id from ha_queue where active and (issues<>'{}' or verified<=now()-interval '90 days' or ((select strict_mode from ha_policy) and (held or verified is null))) order by (issues<>'{}') desc,reports desc,score,id limit 150);
get diagnostics n=row_count;
update ha_review set held=true where not held and (verified<=now()-interval '90 days' or (verified is null and id in(select id from questions where not active)));
return n;end$$;
revoke all on function ha_tick(),ha_guard(),ha_report(),ha_track(),ha_scan(questions),ha_hash(questions) from public,anon,authenticated;
revoke all on ha_queue,ha_history,ha_review,ha_policy from public,anon,authenticated;
select cron.schedule('ha-v3-check','17 * * * *','select game_private.ha_tick()');
select count(*) n,count(*) filter(where duplicate) d from ha_queue;
create or replace function game_private.ha_admin(p jsonb) returns jsonb language plpgsql security definer set search_path=pg_catalog,game_private as $$
declare u uuid:=auth.uid(); op text:=p->>'op'; k bigint:=(p->>'id')::bigint; q questions; prev questions; why text:=trim(p->>'reason'); result jsonb;begin
if u is null or not exists(select from admins a join auth.users au on au.id=a.id where a.id=u and not au.is_anonymous) then raise exception 'Yönetici yetkisi gerekli' using errcode='42501';end if;
if op='list' then
with pool as materialized(select *,case when score>=95 then 'Güvenilir' when score>=80 then 'İnceleme bekliyor' when score>=50 then 'Şüpheli' else 'Bozuk' end grade from ha_queue),
filtered as (select * from pool a where not exists(select from jsonb_each_text(coalesce(p->'filters','{}')) e where e.value<>'' and position(lower(e.value) in lower(coalesce(to_jsonb(a)->>e.key,'')))=0)
and case p->>'state' when 'held' then held when 'live' then active when 'dup' then duplicate when 'report' then reports>0 when 'missing' then verified is null else true end),
page as (select * from filtered order by reports desc,duplicate desc,score,id limit 15 offset greatest(0,(p->>'offset')::int))
select jsonb_build_object('total',(select count(*) from filtered),
'stats',(select jsonb_build_object('Toplam',count(*),'Yayında',count(*) filter(where active),'Karantina',count(*) filter(where held),'Mükerrer adayı',count(*) filter(where duplicate),'Bildirilen',count(*) filter(where reports>0),'Ortalama',round(avg(score),1),'Doğrulanmamış',count(*) filter(where verified is null),'Onarılan',(select count(distinct id) from ha_history where prior is not null and prior-'active'<>current_row-'active'),'Son tarama',max(checked)) from pool),
'groups',(select jsonb_agg(t) from (select coalesce(category,question_type,grade) label,count(*) n,round(avg(score),1) mean,count(*) filter(where score>=95) good from pool group by grouping sets((category),(question_type),(grade)) order by 1)t),
'rows',coalesce((select jsonb_agg(to_jsonb(a)||jsonb_build_object('q',to_jsonb(b),'original',(select prior from ha_history where id=a.id and prior is not null order by seq limit 1),'history',(select jsonb_agg(h order by seq desc) from (select seq,ts,actor,reason from ha_history where id=a.id order by seq desc limit 15)h))) from page a join questions b using(id)),'[]')) into result;
return result;end if;
if op='batch' then
for q in select b.* from questions b join ha_review r using(id) where b.id in(select value::bigint from jsonb_array_elements_text(p->'ids')) and r.verified is null limit 15 for update of b loop perform ha_scan(q);end loop;return '{}';end if;
select * into strict q from questions where id=k for update;
if ha_hash(q) is distinct from p->>'fp' or coalesce(length(why),0)<4 then raise exception 'İçerik değişti veya gerekçe eksik.';end if;
perform set_config('ha.reason',why,true);
if op='verify' then
if p->'checks' is distinct from '[true,true,true,true,true,true]'::jsonb or length(why)<12 or exists(select from question_reports where question_id=k and not resolved) then raise exception 'Altı kontrolü, açık bildirimleri ve kaynak kaydını tamamlayın.';end if;
update ha_review set verified=now(),reviewer=u,evidence=why,held=false where id=k and fp=ha_hash(q) and issues='{}' and base=60;
if not found then raise exception 'Önce işaretli sorunları düzeltin.';end if;
elsif op='publish' then update questions set active=true where id=k;
elsif op in ('hold','rescan','offline') then update questions set active=false where id=k;
if op='rescan' then perform ha_scan(q);elsif op='hold' then update ha_review set held=true,verified=null,reviewer=null,evidence=null where id=k;end if;
elsif op='undo' then
select (jsonb_populate_record(null::questions,prior)).* into strict prev from ha_history where id=k and seq=(p->>'seq')::bigint and prior is not null;
update questions set (category,topic,stem,choices,correct,explanation,source,source_page,exam_name,exam_year,question_type,active)=(prev.category,prev.topic,prev.stem,prev.choices,prev.correct,prev.explanation,prev.source,prev.source_page,prev.exam_name,prev.exam_year,prev.question_type,false) where id=k;
else raise exception 'Geçersiz işlem';end if;
insert into ha_history(id,prior,current_row,actor,reason) select k,to_jsonb(q),to_jsonb(b),u,op||' · '||why from questions b where id=k and b is not distinct from q;
return '{}';end$$;
revoke all on function game_private.ha_admin(jsonb) from public,anon;
grant execute on function game_private.ha_admin(jsonb) to authenticated;
CREATE OR REPLACE FUNCTION public.game_action(action text, payload jsonb DEFAULT '{}'::jsonb)
 RETURNS jsonb
 LANGUAGE sql
 SET search_path TO ''
AS $function$
 select case when action='admin_ha' then game_private.ha_admin(payload) when action='admin_users' then game_private.admin_users(payload)
 when action='admin_quality_list' then game_private.admin_question_quality('list',payload)
 when action='admin_quality_mark' then game_private.admin_question_quality('mark',payload)
 when action='admin_legislation_list' then game_private.admin_legislation('list',payload)
 when action='admin_legislation_check' then game_private.admin_legislation('check',payload)
 when action='admin_legislation_approve' then game_private.admin_legislation('approve',payload)
 when action='admin_legislation_hold' then game_private.admin_legislation('hold',payload)
 when action='maintenance_start' then jsonb_build_object('maintenance',game_private.maintenance_notice('start'))
 when action='maintenance_status' then jsonb_build_object('maintenance',game_private.maintenance_notice('status'))
 else game_private.group_route(action,payload)||jsonb_build_object('maintenance',game_private.maintenance_notice('status')) end
$function$
;
commit;

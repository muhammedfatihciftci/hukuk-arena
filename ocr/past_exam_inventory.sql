-- Read-only inventory. Run with the same private role as the quality audit.
-- A pass requires a fresh review of this exact source and answer, not just clean OCR.
with pool as (
 select q.id,q.category,q.active,
 concat_ws(' ',q.exam_name,q.stem) ~* '(uyarla|uyaria|güncellen|güncelleme|güncel mevzuata göre|değişen mevzuat|özgün soru|deneme sorusu)' as adapted,
 coalesce(v.issues='{}' and not v.duplicate and v.reports=0 and
   not v.held and v.fp=game_private.ha_hash(q) and v.score=100 and
   v.verified>now()-interval '90 days' and nullif(trim(v.evidence),'') is not null and
   q.exam_year is not null and q.source_page>0 and trim(q.exam_name)<>'' and
   jsonb_array_length(q.choices)=5 and q.correct between 0 and 4,false) as ok,
 row_number() over (partition by lower(regexp_replace(q.stem,'[^[:alnum:]]','','g')),
    (select array_agg(lower(trim(c)) order by lower(trim(c))) from jsonb_array_elements_text(q.choices) c)
    order by v.verified desc nulls last,q.id) as occurrence
 from game_private.questions q left join game_private.ha_queue v using(id)
 where q.question_type='exam' and q.category<>'Milletlerarası Kamu Hukuku'
), classified as (
 select *,case when adapted then 'adapted' when occurrence>1 then 'duplicate'
 when ok then 'ready' else 'review' end as stage from pool
)
select coalesce(category,'TOPLAM') as subject,count(*) as records,
 count(*) filter(where stage='adapted') as excluded,
 count(*) filter(where stage='duplicate') as duplicates,
 count(*) filter(where stage='review') as pending,
 count(*) filter(where stage='ready') as ready,
 count(*) filter(where active) as active,
 case when grouping(category)=1 then greatest(0,1000-count(*) filter(where stage='ready')) end as remaining
from classified group by rollup(category) order by grouping(category),category;
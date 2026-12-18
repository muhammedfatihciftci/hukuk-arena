-- Set law number, article and optional paragraph below.
WITH target(law_no,article,para) AS (VALUES ('2709','85',NULL::text))
SELECT DISTINCT l.question_id,l.version_sha,l.option_index,l.paragraph,l.state,
 (s.content_hash IS DISTINCT FROM l.source_hash) AS stale
FROM game_private.option_law_1412 l
JOIN target t USING(law_no,article)
JOIN game_private.legislation_sources s USING(law_no)
WHERE (t.para IS NULL OR t.para=l.paragraph)
ORDER BY 1,2,3;
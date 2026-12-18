BEGIN;
SET LOCAL lock_timeout = '2s';
CREATE TABLE game_private.option_law_1412 (
 question_id bigint NOT NULL REFERENCES game_private.questions(id) ON DELETE RESTRICT,
 version_sha text NOT NULL CHECK(version_sha ~ '^[a-f0-9]{64}$'),
 option_index smallint NOT NULL CHECK(option_index BETWEEN 0 AND 4),
 law_no text NOT NULL REFERENCES game_private.legislation_sources(law_no),
 article text NOT NULL CHECK(btrim(article)<>''),
 paragraph text NOT NULL CHECK(btrim(paragraph)<>''),
 source_hash text NOT NULL CHECK(btrim(source_hash)<>''),
 source_url text NOT NULL,
 exam_date date, reviewed_on date,
 historical_source text, historical_hash text,
 exam_match boolean, current_match boolean,
 comparison text CHECK(comparison IN ('GUNCEL','DEGISMIS','MULGA','TARTISMALI')),
 rationale text NOT NULL CHECK(btrim(rationale)<>''),
 state text NOT NULL DEFAULT 'NEEDS_MANUAL_REVIEW'
 CHECK(state IN ('NEEDS_MANUAL_REVIEW','REVIEWED')),
 CHECK(state <> 'REVIEWED' OR (exam_date IS NOT NULL AND reviewed_on IS NOT NULL
 AND reviewed_on >= exam_date AND comparison IS NOT NULL
 AND exam_match IS NOT NULL AND current_match IS NOT NULL
 AND length(trim(coalesce(historical_source,'')))>0
 AND length(trim(coalesce(historical_hash,'')))>0)),
 PRIMARY KEY(question_id, version_sha, option_index, law_no, article, paragraph, source_hash)
);
ALTER TABLE game_private.option_law_1412 ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON game_private.option_law_1412 FROM PUBLIC, anon, authenticated;
CREATE INDEX option_law_1412_impact ON game_private.option_law_1412(law_no,article,paragraph,question_id);
COMMIT;
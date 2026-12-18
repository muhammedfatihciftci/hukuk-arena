BEGIN READ ONLY;
SELECT to_regclass('game_private.option_law_1412') AS before_table,
 count(*) FILTER(WHERE question_type='exam') AS mcq,
 count(*) FILTER(WHERE question_type='exam' AND active) AS active_mcq,
 (SELECT count(*) FROM game_private.legislation_sources) AS sources,
 (SELECT count(*) FROM game_private.legislation_question_links l JOIN game_private.questions q ON l.question_id=q.id WHERE q.question_type='exam') AS prior_links
FROM game_private.questions;
ROLLBACK;
BEGIN;
LOCK TABLE game_private.option_law_1412 IN ACCESS EXCLUSIVE MODE NOWAIT;
DO $$ BEGIN
IF EXISTS (SELECT 1 FROM game_private.option_law_1412) THEN
 RAISE EXCEPTION 'Nonempty review table. Rollback aborted.';
END IF;
END $$;
DROP TABLE game_private.option_law_1412 RESTRICT;
COMMIT;
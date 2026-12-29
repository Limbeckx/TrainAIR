-- 006_karoo_export_retries.sql: preserve failed export attempts and allow explicit retries.
-- Existing 005 rows become attempt 1 with no retry parent. The old unique source
-- index is replaced by (a) one initial attempt per source identity, (b) at most
-- one retry per failed export attempt, and (c) unique attempt numbers per source.
DROP INDEX IF EXISTS idx_karoo_workout_exports_source;

ALTER TABLE karoo_workout_exports ADD COLUMN attempt_number INTEGER NOT NULL DEFAULT 1;

ALTER TABLE karoo_workout_exports ADD COLUMN retry_of_export_id TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS idx_karoo_workout_exports_initial_source
    ON karoo_workout_exports (
        plan_id, version_id, generation_id, session_key, session_id, workout_id, source_hash
    )
    WHERE retry_of_export_id IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_karoo_workout_exports_retry_of
    ON karoo_workout_exports (retry_of_export_id)
    WHERE retry_of_export_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_karoo_workout_exports_attempt
    ON karoo_workout_exports (
        plan_id, version_id, generation_id, session_key, session_id, workout_id, source_hash,
        attempt_number
    );

CREATE INDEX IF NOT EXISTS idx_karoo_workout_exports_version
    ON karoo_workout_exports (plan_id, version_id, updated_at DESC);

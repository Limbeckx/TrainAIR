-- 004_plan_generations.sql: append-only draft generation records per plan version.
CREATE TABLE IF NOT EXISTS plan_generations (
    generation_id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL,
    version_id TEXT NOT NULL,
    version_number INTEGER NOT NULL CHECK (version_number >= 1),
    rider_id TEXT NOT NULL,
    engine_input TEXT NOT NULL,
    engine_output TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    scheduling_input_hash TEXT NOT NULL,
    actionability_assessment TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (plan_id) REFERENCES saved_plans (plan_id),
    FOREIGN KEY (version_id) REFERENCES plan_versions (version_id)
);

CREATE INDEX IF NOT EXISTS idx_plan_generations_version
    ON plan_generations (plan_id, version_id, created_at DESC);

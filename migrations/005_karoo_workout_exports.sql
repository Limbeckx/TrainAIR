-- 005_karoo_workout_exports.sql: minimal per-workout Karoo export state.
CREATE TABLE IF NOT EXISTS karoo_workout_exports (
    export_id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL,
    version_id TEXT NOT NULL,
    version_number INTEGER NOT NULL CHECK (version_number >= 1),
    generation_id TEXT NOT NULL,
    rider_id TEXT NOT NULL,
    session_key TEXT NOT NULL,
    session_id TEXT NOT NULL,
    workout_id TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    reviewed_payload TEXT NOT NULL,
    planned_date TEXT NOT NULL,
    provenance TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('sending', 'staged', 'failed', 'unknown')),
    confirmed_at TEXT NOT NULL,
    confirmed_revision INTEGER NOT NULL CHECK (confirmed_revision >= 0),
    hammerhead_workout_id TEXT,
    receipt TEXT,
    error_code TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (plan_id) REFERENCES saved_plans (plan_id),
    FOREIGN KEY (version_id) REFERENCES plan_versions (version_id),
    FOREIGN KEY (generation_id) REFERENCES plan_generations (generation_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_karoo_workout_exports_source
    ON karoo_workout_exports (
        plan_id, version_id, generation_id, session_key, session_id, workout_id, source_hash
    );

CREATE INDEX IF NOT EXISTS idx_karoo_workout_exports_version
    ON karoo_workout_exports (plan_id, version_id, updated_at DESC);

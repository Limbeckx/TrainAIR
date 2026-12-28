-- 003_session_feedback.sql: manual session status and optional RPE per plan version.
CREATE TABLE IF NOT EXISTS session_feedback (
    feedback_id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL,
    version_id TEXT NOT NULL,
    version_number INTEGER NOT NULL CHECK (version_number >= 1),
    rider_id TEXT NOT NULL,
    session_key TEXT NOT NULL,
    alternative_id TEXT,
    slot_id TEXT,
    identity_key TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('scheduled', 'completed', 'skipped', 'missed')),
    rpe INTEGER CHECK (rpe IS NULL OR (typeof(rpe) = 'integer' AND rpe BETWEEN 1 AND 10)),
    source TEXT NOT NULL CHECK (source = 'manual'),
    source_version_id TEXT NOT NULL,
    source_version_number INTEGER NOT NULL CHECK (source_version_number >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (version_id, session_key, identity_key),
    CHECK (
        (alternative_id IS NOT NULL AND slot_id IS NULL AND identity_key = 'alternative:' || alternative_id)
        OR
        (alternative_id IS NULL AND slot_id IS NOT NULL AND identity_key = 'slot:' || slot_id)
    ),
    FOREIGN KEY (plan_id) REFERENCES saved_plans (plan_id),
    FOREIGN KEY (version_id) REFERENCES plan_versions (version_id),
    FOREIGN KEY (source_version_id) REFERENCES plan_versions (version_id)
);

CREATE INDEX IF NOT EXISTS idx_session_feedback_version
    ON session_feedback (plan_id, version_id);

-- 001_initial.sql: single-rider local saved-plan storage schema.
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS onboarding_submissions (
    submission_id TEXT PRIMARY KEY,
    rider_id TEXT NOT NULL,
    confirmed_at TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS planning_requests (
    request_id TEXT PRIMARY KEY,
    rider_id TEXT NOT NULL,
    source_submission_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (source_submission_id) REFERENCES onboarding_submissions (submission_id)
);

CREATE TABLE IF NOT EXISTS scheduling_results (
    result_id TEXT PRIMARY KEY,
    rider_id TEXT NOT NULL,
    source_submission_id TEXT NOT NULL,
    status TEXT NOT NULL,
    result_version TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (source_submission_id) REFERENCES onboarding_submissions (submission_id)
);

CREATE TABLE IF NOT EXISTS rider_decisions (
    decision_set_id TEXT PRIMARY KEY,
    rider_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_plans (
    plan_id TEXT PRIMARY KEY,
    rider_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    current_version_number INTEGER NOT NULL CHECK (current_version_number >= 1),
    current_version_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('blocked', 'confirmation_required', 'ready_for_engine')),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    FOREIGN KEY (current_version_id) REFERENCES plan_versions (version_id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE IF NOT EXISTS plan_versions (
    version_id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL,
    rider_id TEXT NOT NULL,
    version_number INTEGER NOT NULL CHECK (version_number >= 1),
    created_at TEXT NOT NULL,
    change_reason TEXT NOT NULL CHECK (length(trim(change_reason)) > 0),
    source TEXT NOT NULL CHECK (source IN ('initial', 'adjustment')),
    submission_id TEXT NOT NULL,
    planning_request_id TEXT NOT NULL,
    scheduling_result_id TEXT NOT NULL,
    rider_decisions_id TEXT NOT NULL,
    rule_set_id TEXT NOT NULL,
    rule_set_version TEXT NOT NULL,
    rule_set_content_hash TEXT NOT NULL,
    assessment_placeholders TEXT NOT NULL,
    UNIQUE (plan_id, version_number),
    FOREIGN KEY (plan_id) REFERENCES saved_plans (plan_id),
    FOREIGN KEY (submission_id) REFERENCES onboarding_submissions (submission_id),
    FOREIGN KEY (planning_request_id) REFERENCES planning_requests (request_id),
    FOREIGN KEY (scheduling_result_id) REFERENCES scheduling_results (result_id),
    FOREIGN KEY (rider_decisions_id) REFERENCES rider_decisions (decision_set_id)
);

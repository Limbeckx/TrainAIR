-- 002_indexes.sql: lookup indexes for saved plans and version history.
CREATE INDEX IF NOT EXISTS idx_plan_versions_plan_id ON plan_versions (plan_id, version_number);
CREATE INDEX IF NOT EXISTS idx_saved_plans_rider_id ON saved_plans (rider_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_planning_requests_submission ON planning_requests (source_submission_id);

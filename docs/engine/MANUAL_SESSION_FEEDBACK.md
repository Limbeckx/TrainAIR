# Manual session status and RPE (single-rider local mode)

**Status:** implemented local single-rider prototype scope for issue #63, linked to US-029 and
US-030. Synthetic data only. US-029 and US-030 remain open because activity-matched completion and
other acceptance criteria remain outside this work.

This slice adds manual rider-reported session feedback to the saved-plan calendar. A rider can mark a
confirmed calendar placement as **Completed**, **Skipped**, or **Missed**, optionally record RPE from
1 through 10, edit feedback later, explicitly clear RPE, and see the same values after browser reload
or API restart.

## 1. Product decisions

- API status values: `scheduled`, `completed`, `skipped`, `missed`.
- `scheduled` is the default. Every other status requires an explicit rider action.
- Missed or completed status is never inferred automatically from the date.
- RPE is an optional whole number from 1 through 10. RPE can be added, edited or cleared later; the
  clear operation is explicit (`clear_rpe: true`) and the stored/returned record omits `rpe` rather
  than storing `null`.
- Manual completion is a rider-reported status, not an activity-matched completion assessment.
- No training load, duration × RPE, progression, adaptation, missed-session stacking, rescheduling,
  pain/illness workflow or production engine generation is calculated or implemented.
- Only confirmed calendar placements can receive feedback. Candidates, pending or declined
  placements, assessment placeholders and unknown/cross-plan references are rejected.
- The current plan version remains mutable with optimistic revision checks; earlier versions remain
  immutable/read-only.

## 2. Architecture and dependency direction

```text
Browser onboarding/calendar UI
        |
        v
apps/web/local_api.py (loopback HTTP boundary)
        |
        v
src/trainair_plans.py (SavedPlanService: validation, IDs/timestamps, feedback use cases)
        |-- trainair_scheduling.py (synthetic scheduling boundary)
        |-- trainair_contracts.py (JSON Schema validators + session-feedback contract)
        |-- trainair_rules.load_rule_set (verified test-only rule fixture)
        |
        v
src/trainair_storage.py (SQLiteSingleRiderStore implements SavedPlanStore)
        |
        v
SQLite: session_feedback table (migration 003_session_feedback.sql)
```

The SQLite adapter remains outside `src/trainair_engine/`; the pure engine stays I/O-free and
deterministic. `src/trainair_engine/ports.py` extends `SavedPlanStore` with
`list_session_feedback(...)` / `save_session_feedback(...)` and the optional `carried_feedback`
argument for new versions.

### Stable session identity

Session identity is the pair `session_key` plus either `alternative_id` or `slot_id` — never an array
index or a date alone. In the synthetic scheduling boundary, `session_key` and `alternative_id`
derivation intentionally excludes the per-request `request_id`, so the same logical session and civil
placement keep the same identity across plan versions/adjustments. A different placement date,
duration, session template or rule-set reference produces a different identity.

## 3. Contract

`docs/contracts/session-feedback.schema.json` **0.1.0** is a separate versioned contract; saved-plan
0.1.0 and plan-version 0.1.0 shapes remain unchanged. Fields:

- `contract_version`: `"0.1.0"`
- `feedback_id`, `plan_id`, `version_id`, `version_number`, `rider_id`
- `session_identity`: `{session_key, alternative_id}` or `{session_key, slot_id}` (exactly one)
- `status`: `scheduled | completed | skipped | missed`
- optional `rpe`: integer 1–10 (absent when not recorded or explicitly cleared)
- `source`: `"manual"`
- `source_version_id`, `source_version_number`: version where the rider feedback originated
- `created_at`, `updated_at`: UTC timestamps

Valid and invalid synthetic examples are in `docs/contracts/examples/`; invalid examples include
RPE 0, 11, fractions, strings, `null`, booleans, and missing/conflicting identity fields.
`completion-assessment` is not used or modified because it requires a confirmed activity match.

## 4. SQLite persistence

`migrations/003_session_feedback.sql` adds `session_feedback`:

- `feedback_id` primary key; foreign keys `plan_id -> saved_plans(plan_id)`,
  `version_id -> plan_versions(version_id)`, `source_version_id -> plan_versions(version_id)`.
- `UNIQUE (version_id, session_key, identity_key)` enforces one feedback record per version and
  stable session identity (`identity_key` is `alternative:<id>` or `slot:<id>`, with a CHECK matching
  exactly one of `alternative_id`/`slot_id`).
- `status` CHECK, `rpe` CHECK (integer 1–10 or omitted), `source = 'manual'`, timestamps.
- Migration 003 only adds the new table/index; existing submissions, requests, results, decisions,
  plans and versions are preserved. Migration bookkeeping remains numbered/parameterized.

The application service assigns new feedback IDs and timestamps and uses the existing store port.
`save_session_feedback` runs in an explicit `BEGIN IMMEDIATE` transaction, verifies
`expected_revision`, updates only the current version's feedback, and conditionally increments the
saved-plan revision; stale/concurrent writers get `SaveConflict` (409). Update keeps `feedback_id`
and `created_at`, changes values/`updated_at`, and keeps the source-version reference.

## 5. API and response projection

Minimum new endpoint (POST and PUT aliases like decisions):

`POST|PUT /api/plans/{plan_id}/session-feedback`

Request body:

```json
{
  "expected_revision": 2,
  "session_identity": {"session_key": "...", "alternative_id": "..."},
  "status": "completed",
  "rpe": 7
}
```

- `status` is required and must be one of the four statuses.
- `rpe` must be a whole JSON integer 1–10; `0`, `11`, fractions, strings, booleans and `null` are
  rejected (`422 INVALID_RPE`).
- To clear RPE, send `"clear_rpe": true` and omit `rpe`; combining both is rejected
  (`422 RPE_CLEAR_CONFLICT`). Omitting both preserves an existing RPE on update.
- `expected_revision` is required (`400` if missing/invalid); stale writes return `409 conflict`.
- Unknown plan -> `404 plan_not_found`. Invalid session identity/reference or cross-plan/assessment
  reference -> `422 INVALID_SESSION_REFERENCE`. Known but candidate/pending/declined/unconfirmed
  placement -> `422 PLACEMENT_NOT_CONFIRMED`.
- Existing API protections (127.0.0.1 binding, JSON Content-Type, 256 KiB limit, Host/Origin
  allowlist, bounded concurrency, Connection close on body errors, non-finite JSON rejection, notes
  exclusion, generic 500) remain in force.

`GET /api/plans/{plan_id}` returns top-level `session_feedback` for the current version.
`GET /api/plans/{plan_id}/versions/{n}` returns that version's `session_feedback` (with
`read_only: true` for superseded versions and `false` for the current version). `POST /api/schedule`,
`POST`/`PUT /api/plans/{id}/decisions` and the feedback write responses include the current
`session_feedback` projection. Saved-plan and plan-version contract objects themselves are unchanged.

### Confirmed placement eligibility

The service and calendar use the same rule against the stored scheduling result:

- A multi-option session requires a confirmed selection decision for the chosen `alternative_id`.
- If the chosen placement has an outside-target conflict, that conflict must also be explicitly
  confirmed.
- A single eligible placement with no required confirmation is deterministically placed by the
  scheduling boundary and counts as confirmed.
- Anything else (candidate, pending, declined, placeholder, unknown or another plan's session whose
  identity is not present) is rejected.

## 6. Adjustment carry-forward behavior

When a new plan version is created, `SavedPlanService` loads feedback from the version being
superseded and computes the new version's confirmed placements (session identity + confirmed
placement unchanged). For each match:

- Insert a new `feedback_id` for the new version with a fresh feedback table row;
- copy `session_identity`, `status`, optional `rpe`, `source: "manual"`, original
  `created_at`, and set `updated_at` to the adjustment time;
- preserve the original `source_version_id` / `source_version_number` (the source version where the
  rider recorded the feedback);
- validate the resulting record against `session-feedback` 0.1.0.

Non-matching feedback is not copied: it remains only in the earlier read-only version. Earlier
version feedback rows are never rewritten. A new version with no matching confirmed placement starts
with no feedback for that session. Editing carried feedback later keeps its source-version reference
and leaves superseded versions untouched.

## 7. Web behavior

- Only confirmed calendar session cards show feedback controls: status select (Scheduled, Completed,
  Skipped, Missed), optional RPE numeric input with whole-number 1–10 validation, **Save session
  feedback**, explicit **Clear RPE** when RPE is present, and per-card Saving/Saved/Save failed with
  **Retry save**.
- Weekly summary per week shows `Scheduled`, `Completed`, `Skipped`, and `Missed` counts for
  confirmed calendar placements only (assessment placeholders are not counted). No load scores or
  adaptation recommendations are shown.
- Feedback and current revision are restored after browser reload and API restart via
  `GET /api/plans/{id}`/localStorage last-plan ID.
- Historical versions show recorded feedback read-only ("Recorded status… · RPE…") with no
  select/input/save controls.
- Saved plans → Back still fetches the latest current plan and refreshes feedback/revision; closing
  Saved plans mid-adjustment still preserves unsaved inputs and adjustment mode.

## 8. Verification

- `tests/trainair_engine/test_session_feedback.py`: contract status/RPE boundaries; save/edit/clear;
  persistence across API restart; rejection of invalid status/RPE/clear combinations, stale
  revisions, concurrent writes, candidates/pending/declined/unknown/cross-plan references; current
  mutable vs historical read-only; carry-forward and non-carry-forward with source version.
- `tests/trainair_engine/test_storage.py`: migration 003 preserves a populated pre-003 database,
  schema versions `[1, 2, 3]`, feedback FK/unique constraint.
- `docs/contracts/tests/test_contracts.py`, `apps/web/src/SavedPlansFlow.test.jsx` (web save failure,
  retry, reload, historical read-only, weekly counts, Saved plans → Back), existing flow tests, and a
  real-browser journey against the actual local API and a fresh SQLite database.

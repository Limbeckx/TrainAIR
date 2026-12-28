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
index or a date alone. In the synthetic scheduling boundary, a new plan derives `session_key` and
`alternative_id` from its planning request's `request_id` exactly as before, preserving IDs for
pre-existing saved plans. When a plan is adjusted, the service finds the identity seed that
reproduces the superseded version's stored result IDs and passes that seed into the new scheduling
evaluation; an unchanged logical session and civil placement therefore keep the same
`session_key`/`alternative_id` across versions while changed dates, durations, templates or
rule-set references produce different identities. Stored plans from before migration 003 are never
rewritten: decisions and adjustments reconcile with their existing IDs, and feedback carry-forward
compares the inherited identity against the new confirmed placements.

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

- `tests/trainair_engine/test_session_feedback.py`: contract status/RPE boundaries; save/edit/clear
  including POST/PUT aliases; persistence across API restart; rejection of invalid status/RPE/clear
  combinations, stale revisions, concurrent writes, candidates/pending/declined/unknown/cross-plan
  references; outside-target confirmation path; confirmed `slot_id` planned-slot API path; current
  mutable vs historical read-only; carry-forward and non-carry-forward with source version;
  pre-existing base-commit populated-database decisions, feedback and adjustment carry-forward.
- `tests/trainair_engine/test_storage.py`: migration 003 preserves a populated pre-003 database,
  schema versions `[1, 2, 3]`, feedback FK/unique constraint.
- `docs/contracts/tests/test_contracts.py`, `apps/web/src/SavedPlansFlow.test.jsx` (web save failure,
  retry, 409-conflict revision refresh, reload, historical read-only, weekly counts, feedback
  identity key including session_key, Saved plans → Back), existing flow tests, and the manual
  browser journey below.

### Reproducible real-browser journey (manual smoke)

The repository's committed web tests use Vitest/jsdom with a mock API; there is no Playwright/
Puppeteer dependency in the repository. To reproduce the manual browser verification against the
actual loopback API and SQLite:

1. From the repository root, with the Python environment used in `apps/web/README.md`:
   ```bash
   rm -rf /tmp/trainair-feedback-smoke && mkdir -p /tmp/trainair-feedback-smoke
   python apps/web/local_api.py --db /tmp/trainair-feedback-smoke/trainair.sqlite3 --migrate
   TRAINAIR_DB_PATH=/tmp/trainair-feedback-smoke/trainair.sqlite3 python apps/web/local_api.py
   ```
   Confirm `Applied migrations: [1, 2, 3]` and health `schema_versions` `[1, 2, 3]`. In another
   terminal run `cd apps/web && npm run dev -- --host 127.0.0.1 --port 5173` and open
   `http://127.0.0.1:5173` in a fresh browser profile/localStorage.
2. Complete onboarding: display name `Feedback Rider`, 18+ checked, Raise FTP 8 weeks, keep
   Mon/Wed 1h, Sat 2h, Sun 1h, enter max sessions per week `6`, optional rider-only notes
   `DOD_FEEDBACK_SECRET_NOTE`, keep the rest of the synthetic defaults, confirm onboarding, then
   `Open scheduling calendar`. Verify `confirmation_required`, the weekly summary starts with one
   confirmed placement, and the confirmed single-option Saturday long-ride card (its short session
   label depends on the generated plan) has status/RPE controls. Click `Choose this option` on one
   Monday candidate (for example the first short-session card) to confirm it.
3. On the confirmed Saturday card select `Completed`, enter RPE `7`, click `Save session feedback`:
   verify `Saved`, Revision `3`, and Week 1 summary updates. Reload the browser: same status/RPE and
   Revision `3` return from `GET /api/plans/{id}`.
4. Stop the API process and start the same command against the same SQLite path; reload the browser:
   same status/RPE and Revision return. Change the Saturday card to `Skipped`, click `Clear RPE`, and
   verify Saved and no RPE value (Revision `4`); save `Completed` with RPE `6` on the confirmed
   Monday card (Revision `5`).
5. Click `Adjust inputs`, change max sessions per week to `7`, continue through review, enter change
   reason `Raise cap after manual feedback`, check confirmation and click
   `Confirm adjustment and create new version`: verify Version `2`, Revision `6`, Week 1 summary
   `Scheduled: 0 · Completed: 0 · Skipped: 1 · Missed: 0`; the Saturday card remains confirmed with
   `Skipped` and no RPE; the Monday card is now a candidate without feedback controls.
6. Open `Saved plans`, click `Open version 1 (read-only)`: verify `Viewing version 1` read-only mode,
   no status/RPE controls or adjust button, Saturday `Recorded status: Skipped · RPE not recorded`,
   Monday `Recorded status: Completed · RPE 6`, and summary Completed `1` / Skipped `1`. Click
   `Back to current plan`: Version 2 controls and Revision `6` return. Verify
   `DOD_FEEDBACK_SECRET_NOTE` is absent from `GET /api/plans/{id}`, version responses and the SQLite
   file bytes. Stop both temporary servers after the smoke run.

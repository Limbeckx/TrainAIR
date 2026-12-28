# Draft workout generation from confirmed calendar placements

Issue #65 adds the local prototype flow:

> Onboarding → confirm calendar placements → Generate draft → validated engine input/output → save generation → display workouts on the confirmed dates → restore after reload/API restart.

Generated output is **draft/test-only and non-actionable**. It is not an approved training plan and does not activate production rules, make runtime `ready_for_engine` reachable, weaken actionability checks, or change numeric training rules.

## 1. Resolved-slot engine input (`engine-input` 0.3.0-draft)

`docs/contracts/engine-input.schema.json` is now `0.3.0-draft`. Existing legacy inputs without `resolved_slots` remain valid for legacy engine tests. `resolved_slots` and `planning_reference` are optional for legacy compatibility and must appear together when present; runtime saved-plan generation requires `resolved_slots`.

Each resolved slot contains:

- `session_key`
- exactly one of `alternative_id` or `slot_id`
- template identity: `week`, `family`, optional `variant`, and `template_index`
- actual confirmed `scheduled_date`
- actual `duration_minutes` and `duration_source`
- `environment`

`planning_reference` identifies the saved `plan_id`, `plan_version_id`, `plan_version_number`, `scheduling_result_id`, and `scheduling_input_hash`.

`src/trainair_generation.py` builds the input server-side from the saved onboarding submission, the current plan version's planning request/scheduling result, and the rider decisions stored in that version. It reuses `SavedPlanService._confirmed_placements` and the deterministic scheduler identity/template helper `planned_session_templates`, which both use the same `session_key` formula and identity seed. Pending, declined, unconfirmed, duplicate, unknown, and cross-plan placements never enter `resolved_slots`. Sessions are never matched by date, array position, or activity name.

Planning-request `structured_experience` must match the confirmed onboarding submission's effective value. The scheduling boundary rejects mismatches with `PLANNING_REQUEST_SUBMISSION_MISMATCH` (HTTP 422), and the generation adapter independently guards persisted mismatches with the same code instead of storing a blocked generation.

When all calendar confirmations are resolved, the scheduler still returns `status: "blocked"` at the engine gate (`ready_for_engine` remains unreachable) but preserves the confirmed placement alternatives and confirmations on the result (with empty `planned_slots` and no plan/session/workout output). This keeps confirmed calendar cards and draft generation available without weakening the gate.

The client sends only `expected_revision` to `POST /api/plans/{plan_id}/generate`; client-supplied engine input/output is rejected with the existing `invalid_request_shape` error.

## 2. Validated generation

Runtime generation goes through `trainair_generation.generate_draft_from_saved_plan`, which calls only `ValidatedEngine(validators=...).generate_plan(...)`; the application service never calls the unvalidated `trainair_engine.engine.generate_plan` core directly. `generate_resolved_engine_input` is the explicit runtime guard requiring non-empty `resolved_slots`.

When `resolved_slots` are present, the engine generates only those slots and uses each slot's actual `scheduled_date`, `duration_minutes`, and `environment`. It resolves the selected template from template identity and uses that template's existing family, intent, and numeric target range without inventing rules. `session_id` is derived deterministically from `session_key`, and `workout_id` from `session_id`; identical input and rule-set content produce identical output. Output sessions/workouts carry `session_key`, `session_family`, `environment`, `template_reference`, and synthetic/test-only markers.

Missing, duplicate, or ambiguous template matches fail closed with a blocked engine result and no partial `sessions`, `workouts`, or `plan_id`:

- `TEMPLATE_NOT_FOUND`
- `DUPLICATE_RESOLVED_SLOT`
- `AMBIGUOUS_TEMPLATE_MATCH`
- `INVALID_RESOLVED_SLOT`
- `RESOLVED_SLOTS_EMPTY`
- `MISSING_PLANNING_REFERENCE`

Legacy engine inputs without `resolved_slots` retain their existing behavior. Actionability remains fail-closed: generated draft output is synthetic/test-only and the stored `actionability_assessment` is non-actionable (`actionable: false`) with blockers. Refusing non-draft or actionable generated output is enforced at the generation boundary.

## 3. Persistence and API

`migrations/004_plan_generations.sql` adds the append-only `plan_generations` table linked by foreign keys to `saved_plans(plan_id)` and `plan_versions(version_id)`. Each row stores:

- `generation_id`, `plan_id`, `version_id`, `version_number`, `rider_id`
- `engine_input`, `engine_output`
- `input_hash`, `scheduling_input_hash`
- `actionability_assessment`
- `created_at`

`SQLiteSingleRiderStore.save_plan_generation` inserts a new row and increments `saved_plans.revision` in one transaction with an expected-revision check; concurrent/stale writes raise `SaveConflict` (HTTP `409`). There is no update/delete path for generations. `get_latest_plan_generation` returns the latest append-only record for a plan version.

`POST /api/plans/{plan_id}/generate` requires `expected_revision`, requires at least one confirmed placement (`RESOLVED_SLOTS_REQUIRED` otherwise), derives all inputs server-side, saves the generation, increments revision, and returns the updated plan/version response with `generation` plus `latest_generation`.

`GET /api/plans/{plan_id}` and `GET /api/plans/{plan_id}/versions/{version_number}` include the version's `latest_generation` projection (`null` when none). Projection adds `draft: true`, `read_only`, and `stale`. Staleness is computed by comparing the generation's stored `scheduling_input_hash` with the version's current `scheduling_result.input_hash`:

- Scheduling decision changes recompute the scheduling result and change its input hash, marking an existing generation stale.
- Session status/RPE feedback alone does not change the scheduling result/input hash, so it does not make the generation stale.
- A new plan version is created without a current generation and requires explicit regeneration. Earlier versions and their generations remain read-only. Session-feedback carry-forward is preserved.

## 4. Web calendar

`apps/web/src/PlanCalendar.jsx` adds a `Generate draft` / `Regenerate draft` button (current version only) with idle, saving (`Generating draft…`), saved (`Draft saved`), failed (`Generate draft failed` + Retry), and stale states. Generated draft workouts appear only on confirmed cards and show workout name/purpose, scheduled date, duration, target power range/FTP fraction, zone, environment, and a draft/test-only notice. Pending/declined/unconfirmed cards never show generated workouts.

After scheduling decisions change, the UI shows a clear stale state and hides stale generated workouts; `Regenerate draft` replaces them. Feedback changes alone do not stale the generation. Reload and API restart restore the saved generation from `latest_generation`. Historical versions display their generation read-only with no generate/regenerate control. Existing status/RPE controls, adjustment flow, Saved plans navigation, and 409 retry behavior are preserved.

## 5. Verification

Run from the repository root with the engine venv (system Python may lack jsonschema dependencies):

```sh
env -u PYTHONPATH .venv/bin/python -m pytest tests/trainair_engine docs/contracts/tests/test_contracts.py -q
cd apps/web && npm test -- --run && npm run build
```

Targeted generation coverage is in `tests/trainair_engine/test_generation.py` and `apps/web/src/SavedPlansFlow.test.jsx`. Tests cover contract validation, resolved-slot mapping, confirmed date/duration/environment passthrough, deterministic IDs/output, fail-closed template diagnostics, runtime rejection without resolved slots, migration preservation, append-only persistence, API reload/restart, 409 conflicts, stale-after-decision vs non-stale-after-feedback, new-version regeneration/read-only history, feedback carry-forward, and the full previous regression suites.

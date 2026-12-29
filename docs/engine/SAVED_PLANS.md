# Saved plans, resume and version history (single-rider local mode)

**Status:** implemented local single-rider prototype scope. Synthetic data only; no authentication,
multi-rider tenancy, production deployment or production engine plan generation is included.

This follow-up turns the stateless onboarding/calendar prototype into a coherent local application:
the rider completes onboarding, schedules sessions, makes explicit decisions, reloads the browser or
restarts the API, and returns to the same saved plan. Actual confirmed form submissions drive the
runtime scheduling flow; the checked-in onboarding fixture is no longer substituted at runtime.

Related stories: US-036 (retain plan history), US-041 (core workflows on web and desktop), issue
#61, and the manual session status/RPE follow-up issue #63 linked to US-029/US-030 (see
`MANUAL_SESSION_FEEDBACK.md`). The local saved-plan, manual-status, and RPE implementations are merged,
but the stories remain open for their distinct remaining criteria: US-036 retention/audit/privacy/LAN
controls and Eyup acceptance; US-041 production authentication/LAN deployment and deferred desktop/platform
criteria; US-029 activity-matched completion, thresholds, and adaptation; and US-030 load calculation,
progression/adaptation, and activity-linked RPE. Manual feedback is not activity-matched completion.

## Target single-owner LAN persistence

The current SQLite mode is a local prototype, not approval for real data on the LAN. The target owner-scoped deployment must add authenticated ownership, encryption, tested backup/restore, retention/deletion, audit, monitoring, and recovery controls before Gate A. Cross-rider tenancy is Later, but record ownership boundaries must remain explicit. See `../requirements/Single_Rider_LAN_Supplement.md`.

## 1. Architecture and dependency direction

```text
Browser onboarding/calendar UI
        |
        v
apps/web/local_api.py (loopback HTTP boundary)
        |
        v
src/trainair_plans.py (SavedPlanService: validation, IDs/timestamps, use cases)
        |-- trainair_scheduling.py (synthetic scheduling boundary; pure deterministic mechanics)
        |-- trainair_contracts.py (JSON Schema validators + SavedPlan/PlanVersion contracts)
        |-- trainair_rules.load_rule_set (verified test-only rule fixture)
        |
        v
src/trainair_storage.py (SQLiteSingleRiderStore implements SavedPlanStore port)
        |
        v
SQLite database at TRAINAIR_DB_PATH (default: var/trainair.sqlite3)
```

The SQLite adapter is **outside** `src/trainair_engine/`. The pure engine remains I/O-free and
deterministic; `src/trainair_engine/ports.py` only defines narrow storage protocols and explicit
ownership/not-found/conflict errors. `trainair_storage` and `trainair_plans` are application-layer
modules registered in `pyproject.toml` alongside the existing adapters. No network, clock, random or
database dependency is added to the pure core.

The local server binds strictly to `127.0.0.1`. Write endpoints validate `Content-Type:
application/json`, enforce a 256 KiB request-size limit, allowlist local Host and optional local
Origin headers, reject chunked bodies and are bounded by a request-concurrency semaphore (default 8,
`TRAINAIR_LOCAL_API_CONCURRENCY`). Request bodies and rider-only notes are never logged. Errors return
JSON with explicit validation (400/422), not-found (404), conflict (409), media/size/permission
(415/413/403), busy (503) or generic internal-error (500) responses.

## 2. Contracts and data model

Existing active contracts are unchanged: `planning-request` 0.4.0, `scheduling-result` 0.2.0 and
`engine-input` 0.3.0-draft. New versioned contracts:

- `saved-plan.schema.json` **0.1.0** — saved plan record: `plan_id`, `rider_id`, created/updated
  timestamps, `current_version_number`, `current_version_id`, `status`, optimistic `revision`,
  `rule_set_reference`, and version summaries (`version_number`, `version_id`, `created_at`,
  `change_reason`, `source`).
- `plan-version.schema.json` **0.1.0** — saved version snapshot: plan/rider/version IDs,
  `version_number`, `created_at`, `change_reason`, `source` (`initial`/`adjustment`), the confirmed
  `onboarding_submission`, `planning_request`, `scheduling_result`, `rider_decisions`,
  `rule_set_reference` and `assessment_placeholders` needed to reconstruct the saved plan. The
  current version is mutable until superseded: rider-decision saves update its result and decisions
  in place with optimistic revision checking; adjustments create a new version and freeze earlier
  versions as immutable/read-only snapshots.
- `session-feedback.schema.json` **0.1.0** — separate manual rider-reported feedback record keyed
  by plan/version/rider and stable session identity (`session_key` + confirmed `alternative_id` or
  `slot_id`), with status (`scheduled`/`completed`/`skipped`/`missed`), optional RPE 1–10, source
  `manual`, source version and timestamps. See `MANUAL_SESSION_FEEDBACK.md`; saved-plan and
  plan-version response shapes remain unchanged.

All three contracts (`saved-plan`, `plan-version`, `session-feedback`) are registered in
`make_contract_validators` and have synthetic valid/invalid examples in
`docs/contracts/examples/`.

SQLite tables in `migrations/001_initial.sql` (+ indexes `002_indexes.sql` and manual feedback
`003_session_feedback.sql`):

| Table | Role |
|---|---|
| `schema_version` | Applied numbered migration version + application timestamp |
| `onboarding_submissions` | Confirmed submissions addressed by server-assigned `submission_id` |
| `planning_requests` | Reconfirmed planning requests linked by FK to the submission |
| `scheduling_results` | Scheduling-boundary results linked to the submission |
| `rider_decisions` | Explicit rider confirmation decision sets |
| `saved_plans` | Current plan metadata, status, current version pointer, optimistic revision |
| `plan_versions` | Version rows linking submission/request/result/decisions/rule reference; current row mutable for decisions until superseded, earlier rows immutable/read-only |
| `session_feedback` | Manual status/RPE feedback per plan version and stable session identity; unique per version/session identity, foreign keys to plans/versions, source version tracked (migration 003; preserves existing rows) |

Foreign keys are enabled on every connection. Runtime SQL uses parameterized queries and explicit
`BEGIN IMMEDIATE` transactions. Optimistic checks compare `expected_revision` (and
`expected_version` where applicable) both in the service and in conditional SQL `UPDATE`/`WHERE`
clauses; concurrent writers get `409 conflict` and cannot overwrite newer state.

### IDs and timestamps

Application-layer `SavedPlanService` assigns new UUID4 record IDs and actual UTC timestamps (with
milliseconds) for newly saved onboarding submissions, planning requests, plans, versions, decision
sets and manual session feedback records. Fixed fixture IDs/timestamps supplied by a client are
overridden on save and never reused for new records. The pure engine/scheduling mechanics remain
deterministic for identical inputs; only application records receive fresh IDs/time.

Session/alternative IDs derive from a per-plan identity seed: a new plan uses its planning request's
`request_id` (retaining pre-existing behavior/IDs), and adjustments inherit the seed that reproduces
the superseded version's stored result IDs. Unchanged placements therefore keep stable
`session_key`/`alternative_id` values across versions, while populated databases created before
migration 003 keep their stored IDs for decisions, feedback and adjustment carry-forward without
rewriting version rows. See `MANUAL_SESSION_FEEDBACK.md`.

### Rider-only notes

`strip_rider_notes` removes any `notes`/`*notes` keys recursively (including `availability_notes` and
notes entries in `removed_fields`) before validation/storage. Notes are not stored in
onboarding/version snapshots, not returned by plan/history APIs, not written to logs and not part of
scheduling canons/hashes. The UI indicates that rider-only notes are not saved to plan history or
sent to the scheduler.

## 3. API and lifecycle

- `POST /api/onboarding` — validates the confirmed submission (`submission_status: confirmed`,
  adult confirmation, onboarding schema), assigns server ID/actual timestamp, strips notes, saves,
  returns `{submission_id, rider_id, confirmed_at, submission_status}`.
- `POST /api/schedule` — validates the planning request, loads the **saved** submission named by
  `source_submission_id`, verifies submission and rider IDs, builds candidates through the existing
  test-only scheduling mechanics and:
  - without `plan_id`: creates `saved_plans` + initial `plan_versions` row (`source: initial`,
    `change_reason: "Initial plan"`), revision 1;
  - with `plan_id`: requires non-empty `change_reason` and `expected_revision` or
    `expected_version`, rejects stale checks with 409, and creates version `N+1`
    (`source: adjustment`) without modifying earlier rows.
- `GET /api/plans` — list saved plans.
- `GET /api/plans/{plan_id}` — saved plan summary + full current version snapshot + current
  `session_feedback` projection.
- `GET /api/plans/{plan_id}/versions/{version_number}` — version snapshot; returns
  `read_only: false` for the current version (still mutable for rider decisions/feedback) and
  `read_only: true` for superseded, immutable versions, plus that version's `session_feedback`.
- `POST` or `PUT /api/plans/{plan_id}/decisions` — requires `rider_decisions` and
  `expected_revision`; re-evaluates against the saved submission/request with the explicit decision
  state (pending/confirmed/declined, selected alternative), updates the current version's result and
  rider decisions in place under optimistic revision checking, increments the plan revision and
  preserves earlier versions.
- `POST` or `PUT /api/plans/{plan_id}/session-feedback` — saves/updates manual status (`scheduled`,
  `completed`, `skipped`, `missed`) and optional whole-number RPE 1–10 for a confirmed placement in
  the current version; requires `expected_revision` (409 on stale writes), rejects unconfirmed/
  unknown/cross-plan references, and clears RPE only with explicit `clear_rpe: true` (never `null`).
  Schedule/decisions/feedback responses include the current `session_feedback` projection.

**Version mutability:** only the current version is mutable. Saving rider decisions updates that
version in place and increments the plan revision. Adjusting confirmed inputs creates a new current
version and freezes the previous version; earlier versions are never rewritten and open read-only.
`GET /api/plans/{plan_id}/versions/{version_number}` reports `read_only: false` only for the current
version and `read_only: true` for superseded versions.

Rider decisions and the scheduling result are stored together per current version so candidate,
selected, confirmed, pending and declined states survive reload/restart. The UI autosaves explicit
choice actions and shows `Saving decisions…`, `Saved`, or `Save failed` with `Retry save`.

## 4. Migrations, backup and restore

Numbered SQL files live in `migrations/` and are applied once each in numeric order; re-running
returns no newly applied migrations and retains recorded versions in `schema_version`.

```sh
TRAINAIR_DB_PATH=var/trainair.sqlite3 python apps/web/local_api.py --migrate
TRAINAIR_DB_PATH=var/trainair.sqlite3 python -m trainair_storage --status --db var/trainair.sqlite3
```

The API applies pending migrations on startup. Back up by stopping the API and copying the SQLite
file or using `sqlite3.Connection.backup`; restore by placing the file at the configured
`TRAINAIR_DB_PATH` and restarting. See `apps/web/README.md` for commands and clean-checkout browser
verification. These local procedures are not sufficient for real-data LAN operation: encryption,
tested restore, retention/deletion, monitoring, and owner-access controls remain release gates.

## 5. Verification scope

- `tests/trainair_engine/test_storage.py` — numbered/repeatable migrations, schema-version record,
  parameterized/FK behavior, configurable `TRAINAIR_DB_PATH`, optimistic conflict.
- `tests/trainair_engine/test_saved_plans.py` — actual submission values vs fixture, fixture fallback
  removed, API restart persistence, all decision states, current-version decision mutability and
  earlier-version immutability, invalid/unknown/mismatch/malformed/security failures, concurrent
  writes without lost updates, change reason + retained version 1, notes exclusion from
  responses/DB/hashes and body-error `Connection: close` / non-finite JSON rejection.
- `docs/contracts/tests/test_contracts.py` — saved-plan/plan-version valid/invalid examples.
- `apps/web/src/SavedPlansFlow.test.jsx` and existing flow tests — actual submission ID, saved
  decisions/feedback, reload restore, version 2 + read-only version 1, feedback save failure/retry,
  RPE validation/clear, weekly counts, historical read-only feedback, loading/empty/load failure
  states, and Saved plans → Back regressions.
- `tests/trainair_engine/test_session_feedback.py` — manual feedback contract boundaries, save/edit/
  clear, restart persistence, confirmed-placement restrictions, stale/concurrent conflicts,
  current-mutable vs historical read-only and adjustment carry/non-carry; see
  `MANUAL_SESSION_FEEDBACK.md`.
- Real browser journey verified with an actual local API, a temporary SQLite database, browser
  reload, API process restart, adjustment to version 2 and read-only version 1, including manual
  session feedback on confirmed placements.

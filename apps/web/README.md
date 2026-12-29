# TrainAIR frontend prototype

This directory contains a React + CSS prototype based on the Flowstep
**TrainAIr (v1)** design file. It is a frontend design prototype, not a complete
TrainAIR application.

## Included

- Import-first onboarding wizard with synthetic prefilled data.
- Profile and explicit 18+ eligibility confirmation.
- Contract-aligned goal selection: `event`, `raise_ftp`, `get_fit`, `ride_farther`.
- No “get faster” goal.
- 8 or 12 weeks for non-event goals; duration hidden for `event`.
- Event details (date, distance, elevation, synthetic ambition) only for an event goal.
- Recent riding step is now **Getting the basics in** (step 3 of 5): seven Monday–Sunday
  daily-availability rows (each with an availability checkbox and hours input, showing the calculated
  weekly total), rides per week, longest recent ride, the three-value structured-training-experience
  picklist, Preferred long-ride day, Plan start date, max sessions per week, indoor/outdoor
  preference, optional blocked date ranges, and rider-only notes. Unchecked days are unavailable;
  checked days require positive hours convertible to whole minutes. Recent break and Other training
  are removed from the UI and submitted data. The separate Availability screen and IANA timezone
  input are removed; scheduling is day-level only (no clock-time/hourly placement).
- Effort/equipment fields, including sensors, indoor setup, optional FTP with source/method/date
  provenance when FTP watts are entered, heart rate, weight and terrain.
- Full review screen with explicit confirmation.
- Local JSON API on `127.0.0.1:8787` that saves the actual confirmed onboarding submission,
  schedules against that saved submission (never the checked-in onboarding fixture), and persists
  saved plans, rider decisions and retained plan versions in local SQLite storage outside the pure
  engine (current version mutable for decisions until superseded; earlier versions immutable/read-only).
  It uses `planning-request` 0.4.0, `engine-input` 0.3.0-draft, `scheduling-result` 0.2.0,
  `saved-plan` 0.1.0 and `plan-version` 0.1.0 and generates no production engine plan. Structured
  experience changes actual engine/scheduling session template selection (New = 3 week-1 templates,
  Some = 4, Experienced = 5 in the test-only complete fixture) without bypassing availability,
  caps, blocked dates or confirmations.
- Saved-plan flow with SQLite persistence, migrations and version retention: onboarding confirmation
  posts the actual form payload and retains the returned submission ID; the calendar creates a
  saved plan version from that ID, saves candidate/selected/confirmed/pending/declined decisions
  through `/api/plans/{id}/decisions` with visible saving/saved/error status, restores the same plan
  after a browser reload or API restart, and lists plans in a Saved plans view with status,
  created/updated timestamps, rule-set version and read-only previous versions. Adjusting a saved
  plan requires a change reason and creates version 2 while version 1 stays unchanged.
- Manual session status/RPE feedback for confirmed calendar placements (issue #63, US-029/US-030):
  status control (Scheduled, Completed, Skipped, Missed), optional whole-number RPE 1–10 with
  explicit clear operation, per-card Saving/Saved/Save failed + Retry (Retry refreshes the latest
  plan revision before resubmitting so a 409 conflict can be retried safely), weekly scheduled/
  completed/skipped/missed counts, persistence across reload/API restart, read-only historical
  display, and carry-forward on adjustment only when session identity and confirmed placement remain
  unchanged (per-plan identity seed inheritance preserves pre-existing stored IDs). No training-load,
  progression, adaptation or activity-matching behavior is included.
- Onboarding-to-calendar flow that posts the explicit planning request and rider decisions, shows
  scheduling conflicts, and lets the rider adjust inputs or explicitly choose/confirm/decline
  returned alternatives. It never silently moves, resizes, ranks or preselects sessions.
- Eight-week calendar view with candidate, selected, confirmed, pending and declined states.
  Assessment placeholders count toward the weekly cap and are no longer given invented dates,
  durations or protocols.
- Explicit KarooMCP staging of one generated draft workout (issues #20/#21/#22): each eligible
  generated workout card has `Review and send to Karoo`; the review shows generated draft/test-only
  provenance, exact source steps and duration/target, exact Karoo conversion and create arguments,
  planned date, Karoo authorization state and last known export state, with a required explicit
  confirmation. Accessible idle/checking/ready/sending/staged/failed/unknown states and exact
  success wording (`Staged on Karoo. Open Workouts on your Karoo and start it when ready.`) are
  implemented; no ride start, completion, plan activation or other-workout change occurs. The UI
  says last known export state, never synchronized, because KarooMCP has no list/read API. A
  definitively `failed` last-known export shows only a separate, freshly checked explicit retry
  confirmation (`Confirm retry and send to Karoo`) that creates a new attempt/receipt while keeping
  prior attempts; `unknown`, in-flight and staged outcomes never show the retry control, and
  `unknown` directs the rider to check Hammerhead/Karoo before manual reconciliation. Karoo
  configuration is server-side only (`TRAINAIR_KAROO_MCP_URL`,
  `TRAINAIR_KAROO_MCP_API_KEY`); no live OAuth/Hammerhead mutation was executed in this PR. See
  `docs/engine/KAROO_EXPORT.md`.
- Browser component tests for the five-step flow, removed Availability screen/timezone, daily-availability
  rows/hour validation and weekly total, structured-experience picklist and request payload, removed
  legacy fields, session-cap conflicts, blocked long rides, invalid inputs, pending/declined choices,
  actual onboarding submission ID use, saved-plan health, decision saving, reload resume, adjustment
  with change-reason validation, version 2 creation, read-only version 1, loading/empty/list/save/load
  failure states.
- Contract-shaped local onboarding submission preview that keeps original imported values separate
  from rider corrections, lists cleared imported keys in `removed_fields`, and marks
  `submission_status: "confirmed"`. The API assigns new record IDs and actual confirmation timestamps
  for newly saved submissions; rider-only notes are never persisted.
- Explicit correction-removal convention: cleared FTP/provenance, unknown heart rate/weight, and
  event-goal `duration_weeks` are omitted from effective values and listed in `removed_fields`.
- Event details are filtered to event goals only; event ambition is editable and the synthetic email
  is read-only and labelled.
- Step changes move focus to the step heading and update a polite live region.
- Responsive layout, semantic labels, keyboard-operable native controls, and visible focus states.
- Light and dark theme tokens inspired by Flowstep’s Forest Cadence theme.
- Synthetic rider data only: Sam Example and `sam.example@example.test`.

## Run locally

SQLite location defaults to `var/trainair.sqlite3` relative to the process working directory and is
configurable with `TRAINAIR_DB_PATH` (a file path; `:memory:` is supported for tests). Database files
and `var/` are gitignored. Numbered migrations live in `migrations/001_initial.sql`,
`migrations/002_indexes.sql`, `migrations/003_session_feedback.sql`,
`migrations/004_plan_generations.sql`, `migrations/005_karoo_workout_exports.sql`, and
`migrations/006_karoo_export_retries.sql`; they record
applied versions in `schema_version` and are repeatable. Migration 003 preserves existing populated
databases; migration 004 adds append-only `plan_generations` records for draft generations; migration
005 adds minimal `karoo_workout_exports` last-known state (source identity/hash, reviewed payload,
planned date, status, confirmation timestamp, Hammerhead ID/receipt, safe error state); 006 adds
`attempt_number`/`retry_of_export_id` history and partial unique indexes for explicit failed-export
retries, and interrupted `sending` rows are marked `unknown` on restart without automatic retry.

Wheel builds package contract schemas/examples, rule schemas/fixtures, engine fixtures, and
migrations 001-006 under `trainair_resources`. The sdist carries the canonical resource files under
`docs/` and `migrations/` and stages the resource subsets into `trainair_resources` when a wheel is
built. `pyproject.toml` includes every application module (including `trainair_karoo_export`) and
declares the official `mcp>=1.24,<2` / `httpx` dependencies; `setup.py`/`MANIFEST.in` perform
build-time staging without duplicating resources in Git.

From the repository root, create the Python environment and run migrations explicitly:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
TRAINAIR_DB_PATH=var/trainair.sqlite3 .venv/bin/python apps/web/local_api.py --migrate
```

The API also applies pending migrations on startup, so explicit `--migrate` is safe before each
fresh start. Migrate alone with `python -m trainair_storage --migrate --db PATH` (or
`--status` to print schema versions/tables).

Start the local API (terminal 1):

```sh
TRAINAIR_DB_PATH=var/trainair.sqlite3 .venv/bin/python apps/web/local_api.py
```

It binds only to `http://127.0.0.1:8787` (override the port with `TRAINAIR_LOCAL_API_PORT`,
concurrency with `TRAINAIR_LOCAL_API_CONCURRENCY`; default 8). Check it with
`curl http://127.0.0.1:8787/api/health`.

Start the web app from `apps/web` (terminal 2):

```sh
npm install
npm run dev
```

Vite serves the app on `http://127.0.0.1:5173` and proxies `/api` to the local API. The local
single-rider flow supports the synthetic 8-week Raise FTP test fixture; it stores data only in the
local SQLite database and never deploys or calls external services.

### API endpoints and local write protections

- `POST /api/onboarding` — validates a confirmed onboarding submission, assigns a new submission ID
  and actual UTC confirmation timestamp, strips rider-only notes, saves it, and returns
  `submission_id`/`confirmed_at`.
- `POST /api/schedule` — loads the saved submission referenced by `planning_request.source_submission_id`,
  verifies rider/submission IDs, evaluates the scheduling boundary and creates saved plan version 1.
  With `plan_id`, `expected_revision`/`expected_version` and a required `change_reason`, it creates a
  new current version (adjustment); earlier versions become immutable/read-only.
- `GET /api/plans` — list saved plans with current status, created/updated timestamps, rule-set
  version, current version and version summaries.
- `GET /api/plans/{plan_id}` — retrieve one plan with its current version snapshot and state.
- `GET /api/plans/{plan_id}/versions/{version_number}` — retrieve a version snapshot; `read_only` is
  `false` for the current version (still mutable for decisions) and `true` for earlier superseded
  versions.
- `POST /api/plans/{plan_id}/decisions` (also `PUT`) — save `rider_decisions` with
  `expected_revision`; stale revisions return `409 conflict` and do not overwrite newer state.
- `POST /api/plans/{plan_id}/session-feedback` (also `PUT`) — save manual session status
  (`scheduled`, `completed`, `skipped`, `missed`) and optional whole-number RPE 1–10 for a confirmed
  placement in the current version; requires `expected_revision` (409 conflict on stale writes),
  rejects candidates/pending/declined/placeholders/unknown/other-plan references, and clears RPE only
  with explicit `clear_rpe: true` (never `null`). `GET /api/plans/{id}` and version responses return
  a top-level `session_feedback` projection without changing saved-plan/plan-version schemas.
- `POST /api/plans/{plan_id}/generate` — generate and save draft workouts from confirmed calendar
  placements for the current plan version. Requires `expected_revision`; all engine input/output is
  derived server-side (client-supplied engine input/output is rejected) and only `ValidatedEngine`
  is called. Returns 409 for stale revisions, increments plan revision on save, and returns
  `generation`/`latest_generation`. `GET /api/plans/{id}` and version responses include
  `latest_generation` (stale after scheduling decision changes, not after status/RPE feedback alone;
  new versions start without a generation; earlier generations are read-only) and `karoo_exports`
  last-known state records.
- `GET /api/karoo/auth-status` — configured/authorized/expires_at state from KarooMCP auth status;
  unconfigured returns configured/authorized false without a network call; never exposes the key.
- `GET /api/karoo/authorization-url` — KarooMCP OAuth authorization URL and redirect URI; safe
  `503 KAROO_NOT_CONFIGURED` when server-side environment variables are missing.
- `GET /api/plans/{plan_id}/versions/{version_number}/workouts/{workout_id}/karoo-export-preview` —
  server-derived exact mapping/review preview plus `last_known_export`; rejects historical/read-only
  versions, stale generations, cross-rider/mismatched relationships and unsupported workouts before
  any KarooMCP network call.
- `POST /api/plans/{plan_id}/versions/{version_number}/workouts/{workout_id}/karoo-export` — body
  must contain only `expected_revision`, reviewed `source_hash` and `confirm: true`; rejects client
  workout payloads, missing/false confirmation, stale revisions (409), read-only versions, stale
  generations, cross-rider access, unsupported workouts and mismatched source hashes before network
  access. Calls only KarooMCP `hammerhead_create_workout` through the official Python MCP client,
  persists `staged`/`failed`/`unknown` export state and returns `export` plus updated plan fields;
  exact repeats return the existing state with `idempotent_replay: true` and no second remote create.
- `POST /api/plans/{plan_id}/versions/{version_number}/workouts/{workout_id}/karoo-export-retry` —
  dedicated explicit retry endpoint for a definitively `failed` latest export attempt. Body must
  contain only `expected_revision`, reviewed `source_hash`, `confirm: true`, and the latest
  `failed_export_id` (missing -> `400 FAILED_EXPORT_ID_REQUIRED`; client-supplied workout payloads
  -> `400 invalid_request_shape`; missing/false confirmation -> `422 CONFIRMATION_REQUIRED`; wrong
  source hash -> `409 SOURCE_HASH_MISMATCH`; stale revision -> `409 conflict`; non-failed/stale/
  unknown target -> `409 KAROO_RETRY_NOT_FAILED`/`KAROO_RETRY_NOT_AVAILABLE` with zero MCP calls).
  It persists a new attempt (`attempt_number` incremented, `retry_of_export_id` set) before the
  single KarooMCP create, preserves all prior attempts/receipts, and returns `export`,
  `idempotent_replay` and updated plan fields. Repeated/concurrent retries for the same
  `failed_export_id` replay the existing retry attempt without another remote create; `unknown`,
  in-flight and succeeded outcomes are never retried and never auto-retry.
- Write requests require `Content-Type: application/json`, a body up to 256 KiB, an allowlisted
  local `Host`/optional `Origin`, and are bounded by a request-concurrency semaphore. Errors return
  JSON with `validation_error`/`PLANNING_REQUEST_SCHEMA_INVALID` (422), `submission_not_found`/
  `plan_not_found` (404), `conflict` (409), `unsupported_media_type` (415), `request_too_large` (413),
  `host_not_allowed`/`origin_not_allowed` (403), `server_busy` (503) or generic `internal_error` (500).

### KarooMCP staging configuration

KarooMCP configuration is server-side environment only: `TRAINAIR_KAROO_MCP_URL` (http(s) URL,
no embedded credentials/query/fragment; use trusted LAN or HTTPS) and
`TRAINAIR_KAROO_MCP_API_KEY` (MCP bearer key). Never place the key in web code, logs, errors,
fixtures, responses or the repository. TrainAIR's local API remains bound to `127.0.0.1` with its
Host/Origin protections. Only `hammerhead_auth_status`, `hammerhead_authorization_url` and
`hammerhead_create_workout` are called through the official Python MCP Streamable HTTP client; the
adapter does not generate FIT/ZWO or call Hammerhead REST directly. PR #70 is merged at
`699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`; live TrainAIR-initiated Karoo/Hammerhead OAuth and workout staging/playback were not
executed for that PR. Earlier KarooMCP OAuth evidence does not prove TrainAIR staging. Use the
manual acceptance checklist in `docs/engine/KAROO_EXPORT.md` only after separate approval.

### Single-owner LAN deployment design

Local development remains loopback-only. The confirmed target is one authenticated owner on the home
LAN from an LXC/VM, but that deployment is not implemented here. The architecture PR must specify an
HTTPS reverse proxy, same-origin frontend/API, validated Host/Origin, secure cookies and CSRF,
owner recovery and protected sessions, and no direct exposure of ports `4173` or `8787`. Do not
disable Host/Origin checks. Coordinate KarooMCP `HAMMERHEAD_PUBLIC_BASE_URL` and the exact HTTPS
Hammerhead callback, and keep TrainAIR authentication distinct from Hammerhead OAuth. Production
manual onboarding must remove synthetic runtime identities; synthetic fixtures remain test-only.
See `docs/requirements/Single_Rider_LAN_Supplement.md`.

### Backup and restore

Stop the API before copying a SQLite database file, or use SQLite's backup command:

```sh
.venv/bin/python - <<'PY'
import sqlite3
source = sqlite3.connect('var/trainair.sqlite3')
backup = sqlite3.connect('var/trainair-backup.sqlite3')
with backup:
    source.backup(backup)
backup.close(); source.close()
PY
```

Restore by stopping the API, placing the backup at the configured `TRAINAIR_DB_PATH` (or pointing
the env var at the backup), and restarting the API; migrations are idempotent and will not reapply
recorded versions.

## Verify

```sh
cd apps/web && npm test && npm run build
```

From the repository root, verify Python storage/API/contracts and local browser flow too:

```sh
.venv/bin/python -m pytest tests/trainair_engine docs/contracts/tests/test_contracts.py -q
```

The Python suite now includes migration repeatability/migration-003 preservation (`test_storage.py`),
restart persistence, actual submission-driven scheduling, all rider-decision states, validation/security
errors, concurrent optimistic writes, note exclusion and version retention (`test_saved_plans.py`),
plus manual session status/RPE contract and API behavior (`test_session_feedback.py`), draft
generation contract/engine/storage/API coverage (`test_generation.py`), KarooMCP mapping/adapter/API/
migration/restart/idempotency/security coverage (`test_karoo_export.py`), packaging declaration/resource
coverage (`test_packaging.py`), and the existing engine/contract suites. The web suite covers the
standalone goal picker, onboarding flow, daily availability and structured-experience picklist,
calendar lifecycle, manual session feedback save/edit/clear/retry/read-only/weekly counts, draft
generation retry/reload/stale/regenerate and read-only historical generations, explicit Karoo review
content/confirmation/staged/failed/unknown/auth/last-known states (`KarooExportReview.test.jsx`), and the
saved-plan/resume/version journey with loading, empty, save-failure and load-failure states.

### Clean-wheel verification

Build the wheel, install it into a clean temporary virtual environment outside the checkout, and run
the smoke test from outside the repository with `PYTHONPATH` unset:

```sh
python -m pip install build
python -m build --wheel --outdir /tmp/trainair-wheel-dist
python -m venv /tmp/trainair-wheel-venv
env -u PYTHONPATH /tmp/trainair-wheel-venv/bin/python -m pip install /tmp/trainair-wheel-dist/*.whl
mkdir -p /tmp/trainair-wheel-smoke
cp scripts/clean_wheel_smoke.py /tmp/trainair-wheel-smoke/
cd /tmp/trainair-wheel-smoke
env -u PYTHONPATH /tmp/trainair-wheel-venv/bin/python clean_wheel_smoke.py
```

The smoke test imports every application and engine module from the venv (including
`trainair_karoo_export`), loads all packaged JSON/SQL resources, applies migrations 001-006 to a
temporary SQLite database, exercises saved-plan resolved-slot draft generation (asserting
synthetic/test-only and non-actionable output), and exercises offline Karoo mapping without network
or OAuth. CI runs this clean-wheel check on Python 3.11 and 3.12.

### Clean-checkout browser verification

1. Run `TRAINAIR_DB_PATH=/tmp/trainair-verify.sqlite3 .venv/bin/python apps/web/local_api.py --migrate`.
2. Start the API with the same `TRAINAIR_DB_PATH`, then `cd apps/web && npm run dev`.
3. Open `http://127.0.0.1:5173`, complete onboarding with values different from the fixture (for
   example display name and daily hours), confirm, and open the scheduling calendar. Verify the
   displayed submission ID is the API-returned ID, not `44444444-4444-4444-8444-444444444444`.
4. Make explicit candidate choices; verify `Saving decisions…`/`Saved` and revision increments.
5. Open `Saved plans`, click `Back`, verify saved selected/confirmed states remain visible; make
   another candidate choice and verify it saves with the latest revision (no 409 conflict).
6. Reload the page; the same plan/version/revision and choices return. Stop and restart the API with
   the same database, reload again, and verify the same state returns.
7. Click `Adjust inputs`, change a confirmed input (for example max sessions), reach review, and
   verify confirmation requires a change reason. Enter a reason and confirm; verify version 2 becomes
   current while version 1 remains unchanged and opens read-only from `Saved plans`.
8. `Saved plans` shows status, created/updated dates and rule-set version; older versions have
   `Open version N (read-only)` and never render Adjust/Choose/Confirm controls. Returning from an
   earlier version through `Saved plans` → `Back` restores the latest current version editable.
   Opening `Saved plans` during the `Adjust inputs` flow and closing it with `Back` preserves
   unsaved form values and adjustment mode (change-reason/review state).
9. On a confirmed calendar session card, set status `Completed`, enter RPE `7`, save, reload the
   browser, and stop/restart the API with the same database: verify the same status/RPE and weekly
   summary return. Change to `Skipped` and click `Clear RPE` (explicit clear; no `null`), reopen an
   earlier version to confirm recorded feedback is read-only, and adjust the plan to verify feedback
   carry-forward only for unchanged confirmed placements (source version recorded) with the
   previous version retaining its own feedback.
   Rider-only notes never appear in plan/history responses, SQLite rows or API logs.
10. On the calendar click `Generate draft`; verify `Generating draft…`/`Draft saved`, generated
    workout name/purpose, scheduled date, duration and target information appear only on confirmed
    cards, and pending/declined cards do not show generated workouts. Reload and restart the API
    with the same database: the generation and workouts return. Save status/RPE and verify the
    generation is not stale; change a scheduling decision and verify the stale state and
    `Regenerate draft` action, then regenerate. Adjust to version 2 and verify it starts without a
    generation (Generate draft required) while version 1 shows its generation read-only.
11. For Karoo staging review (no live Hammerhead mutation without Eyup's separate approval):
    confirm the `Review and send to Karoo` action appears only on eligible generated draft workout
    cards; inspect the review's provenance, exact source/converted steps and payload, authorization
    state and last known export state. With fake/offline tests, verify confirmation is required,
    staged/failed/unknown wording is safe, and no session status/plan actionability/other workout
    changes. Live Karoo OAuth/staging acceptance follows the separate manual checklist in
    `docs/engine/KAROO_EXPORT.md`.

## Scope and handoff

- Flowstep file: `c3b2399d-a4bf-4834-8d77-2dabddc9b763`.
- Flowstep chat history confirmed that the DESIGN.md and React screens were canvas
  components, not standalone files; this prototype provides an actual repository implementation.
- The Flowstep MCP file instructions are empty (`null`).
- No deployed backend, authentication, multi-rider authorization, production encryption/retention,
  or production plan generation is included in the current implementation. The confirmed single-owner
  LAN target is documented in `docs/requirements/Single_Rider_LAN_Supplement.md` and remains gated.
  The only current server is the local JSON API on `127.0.0.1`;
  it persists a single-rider local SQLite database configured by `TRAINAIR_DB_PATH`, outside the
  pure engine, and excludes rider-only notes from saved data.
- “Confirm onboarding” posts the actual contract-shaped submission to `POST /api/onboarding`, keeps
  the API-assigned submission ID/confirmation timestamp, and uses that saved ID when creating the
  saved plan. The calendar persists versions, decisions, rider choices and saved draft generations;
  draft workouts are generated through `ValidatedEngine` but remain test-only and non-actionable.
- Safety screening is explicitly deferred. The prototype states that qualified review is required
  and does not collect or display clinical screening questions or outcomes.

The mapping step is now implemented by `src/trainair_onboarding.py` and
documented in `docs/engine/ONBOARDING_INTEGRATION.md`: confirmed onboarding
submissions map to schema-valid `engine-input` and are passed to
`ValidatedEngine`. `src/trainair_actionability.py` is the application-layer
safeguard: it blocks actionable output while unresolved availability mapping,
safety, unknown field, or other required open diagnostics remain, and it
withholds generated synthetic/test-only output. The production draft remains
blocked; the synthetic test-only fixture is exercised only in test/proof scope. Runtime
`POST /api/plans/{id}/generate` uses validated resolved-slot draft generation and persists a
non-actionable `latest_generation` for the calendar (`docs/engine/DRAFT_GENERATION.md`).
The web calendar calls the local scheduling API, which delegates to
`src/trainair_scheduling.py`; the web app does not import or execute engine code.

Availability product decisions are recorded in
`docs/engine/AVAILABILITY_DECISIONS.md`: **AV-01, AV-05, AV-06, and AV-07
confirmed**; **AV-02, AV-03, AV-04, AV-08, AV-09, and AV-10
confirmed-with-open-detail**, with narrower open details listed there. The
day-level simplification follow-up removes the Availability screen and the
IANA timezone field; Preferred long-ride day, Plan start date and the remaining
scheduling basics moved to **Getting the basics in**. Recorded choices include
a rider-confirmed plan start date (not derived from onboarding `confirmed_at`),
separate hard constraints and soft preferences, rider review for hard and soft
conflicts, explicit rider confirmation for sessions outside soft available-minute
targets, too-short window conflicts without silent resizing/moving, and
start/week-8 FTP assessment placeholders counting toward the session cap.
AV-10 approved defaults set active request version `0.4.0`, inclusive blocked
ranges, single-day `start_date == end_date`, rejection of `start_date > end_date`,
required `structured_experience`, and all seven weekday keys required with
positive minutes = available soft target and `0` = unavailable/no placement;
`time_zone` is removed because planning is day-level only. Weekly-to-dated
production mapping is not implemented; pending confirmation/selection is returned
as `confirmation_required` with competing alternatives and no planned slots.
Active application contracts `planning-request` 0.4.0, `engine-input` 0.3.0-draft, and `scheduling-result` 0.2.0 and synthetic-only mechanics are
implemented; structured-experience profiles are documented in
`docs/engine/STRUCTURED_EXPERIENCE.md`; production engine scheduling and runtime
`ready_for_engine` remain unimplemented/gated. See
`docs/engine/AVAILABILITY_SCHEDULING_DESIGN.md` and `src/trainair_scheduling.py`.

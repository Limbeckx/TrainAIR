# KarooMCP workout staging/export (explicit, test-only drafts)

Status: prototype implementation **merged in PR #70, not live-verified against Hammerhead**.
Merge commit: `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`.
Final feature head: `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`.
This document defines the one-workout staging flow and its manual live-acceptance checklist.
No live TrainAIR-initiated Karoo/Hammerhead OAuth, live Hammerhead mutation, deployment, service
restart, or LXC change was performed for PR #70. Earlier KarooMCP OAuth evidence does not establish
TrainAIR workout staging or playback.

## Product boundary

The flow is:

`confirmed onboarding/plan -> saved plan -> generated draft workouts -> rider reviews one exact workout -> rider explicitly confirms -> TrainAIR calls KarooMCP hammerhead_create_workout -> Hammerhead stages it -> Karoo waits for the rider to select and start it`.

Sending is a **staging-only** side effect:

- it does not start a ride;
- it does not mark a session completed or change manual session status/RPE;
- it does not activate the plan or make `ready_for_engine` reachable;
- it does not change any other workout, plan version, scheduling decision, feedback or generation;
- it does not flip `synthetic`, `test_only`, `draft` or actionability flags;
- it does not approve numeric training rules.

The review UI and the KarooMCP workout text identify the workout as a generated synthetic
draft/test-only item. Generated output remains non-actionable test-only output.

## Verified KarooMCP baseline (read-only inspection)

Inspection date: 2026-12-29.

- Repository: `https://github.com/Limbeckx/KarooMCP`
- Current `main` SHA: `01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55`
  (`feat(workouts): add validated FIT HR support (#27)`)
- Successful main CI run: `51803722738` for that SHA
- No changes were made to KarooMCP.

Actual MCP tool discovery exposes five tools:
`hammerhead_auth_status`, `hammerhead_authorization_url`, `hammerhead_create_workout`,
`hammerhead_update_workout`, and `hammerhead_delete_workout`.

This adapter supports **only**:

1. `hammerhead_auth_status` — no arguments; returns `authorized` (boolean) and `expires_at`
   (number or null).
2. `hammerhead_authorization_url` — no arguments; returns `authorization_url` (HTTPS OAuth URL,
   scope `workout:write`) and `redirect_uri`.
3. `hammerhead_create_workout` — object arguments:
   - `workout` (required): `Workout`
   - `planned_date` (required): ISO date
   - `confirm` (optional boolean; default `false`; mutations are refused with
     `"Mutation refused: set confirm=true"` unless true)

The actual schema snapshot has `$defs` for `Workout`, `Steady`, `Warmup`, `Intervals`,
`Cooldown`, and `FreeRide`. The supported `Steady` shape is:

```json
{
  "type": "steady",
  "duration_seconds": 2700,
  "power": 0.91
}
```

with `type` literal `"steady"`, strict positive integer `duration_seconds`, and optional power
0–3 (FTP fraction). `Workout.name` is 1–200 characters; `name`, `description`, and `author`
must be valid XML 1.0 text and at most 255 UTF-8 bytes including the null terminator. Steps
require at least one entry. KarooMCP renders FIT itself; TrainAIR does not generate FIT/ZWO
or call Hammerhead's REST API.

KarooMCP returns tool results as text JSON content (there is no `structuredContent` or output
schema in the inspected server, although the adapter accepts a structured dict if a future
server returns one). Create success returns a receipt containing `id` (and `idempotent_replay`
when applicable). KarooMCP has **no workout list/read API**; TrainAIR therefore calls its
state the **last known export state**, never "synchronized".

Excluded from this PR: update, delete, workout listing, automatic reconciliation, activity
import, Strava, completion assessment, automatic plan adaptation, FIT/ZWO generation, fit-tool
and any direct Hammerhead REST call.

## Architecture and files

- `src/trainair_karoo_export.py` — device-independent KarooMCP export adapter and pure mapping.
  Uses the official Python MCP client (`mcp.ClientSession` and
  `mcp.client.streamable_http.streamable_http_client`, declared as `mcp>=1.24,<2` because that
  is the first release exposing this Streamable HTTP client name) over Streamable HTTP, with
  `httpx` for the bearer-authorized HTTP client. It performs MCP initialization, tool discovery/schema
  validation, one supported tool call, and safe response parsing. There is no hand-rolled
  JSON-RPC. The pure engine has no Karoo dependency.
- `src/trainair_plans.py` — application service methods for auth status/URL, preview,
  confirmed initial export, and the dedicated explicit retry path for definitively failed
  exports; server-side source/review derivation, revision/generation/provenance/
  confirmation checks, idempotency and persisted outcome state.
- `src/trainair_storage.py` + `migrations/005_karoo_workout_exports.sql` +
  `migrations/006_karoo_export_retries.sql` — persisted export attempts and receipts,
  including retry parent/attempt identity. The current packaged migration set is 001-006 through
  `trainair_resources`.
- `apps/web/local_api.py` — five loopback-only endpoints (auth status, auth URL, preview,
  export, explicit retry); no client-supplied workout payloads.
- `apps/web/src/KarooExportReview.jsx`, `PlanCalendar.jsx`, `pilotApi.js` — per-workout
  "Review and send to Karoo" action, separate explicit retry confirmation for failed
  exports, and accessible last-known/confirmation states.
- `docs/engine/KAROO_EXPORT.md` — this document.

## Configuration and security

Server-side environment variables only:

- `TRAINAIR_KAROO_MCP_URL` — KarooMCP Streamable HTTP endpoint (for example an `/mcp` URL).
  Must be an `http(s)` URL without embedded credentials, query or fragment; the host/port are
  never hardcoded in TrainAIR.
- `TRAINAIR_KAROO_MCP_API_KEY` — the MCP bearer key.

Local development remains bound to loopback (`127.0.0.1`) with its existing `Host`/`Origin`,
`Content-Type`, body-size and concurrency protections. The single-owner LAN mode requires a
separately approved HTTPS reverse-proxy design with same-origin frontend/API traffic, validated
Host/Origin, secure session/CSRF controls, and no direct exposure of ports `4173` or `8787`. Do not
disable the existing protections as a deployment workaround.

KarooMCP must use a coordinated HTTPS callback: `HAMMERHEAD_PUBLIC_BASE_URL` and the callback
registered with Hammerhead must match exactly. Plain HTTP can expose MCP bearer keys and OAuth
codes. TrainAIR owner authentication is distinct from Hammerhead OAuth. The web client never
receives the KarooMCP URL or bearer key. The key is redacted from configuration `repr`/`str`, never
included in error messages, responses, logs, fixtures, or repository files, and transport/provider
errors are converted to fixed safe messages. Configuration is validated before any network call;
missing/partial configuration returns a safe `KAROO_NOT_CONFIGURED`/`KAROO_CONFIG_INVALID` response.
See `../requirements/Single_Rider_LAN_Supplement.md`; these LAN controls are design requirements,
not claims of current implementation.

## Server-side workout mapping

Only exact supported generated workouts are exported. The server derives all fields; a client
cannot submit a workout, planned date, name, text, step list or target.

For each `synthetic_steady` step, the exact mapping is:

```json
{"order": 1, "step_type": "synthetic_steady", "duration_seconds": 2700, "target": {"power_ftp_fraction": 0.91}}
```

->

```json
{"type": "steady", "duration_seconds": 2700, "power": 0.91}
```

- `planned_date` is the linked session's `scheduled_date` (valid ISO `YYYY-MM-DD`).
- The server requires exactly one generated workout and exactly one linked session for the
  `workout_id`, matching rider ownership, plan/version/generation identity, generated status,
  synthetic/test-only provenance, and `actionability_assessment.actionable == false`.
- The session must be a currently confirmed placement; its resolved slot must match the
  confirmed placement identity/date/duration/environment, and step durations must total the
  linked session duration.
- Step order must be sequential starting at 1; step keys are limited to
  `order`, `step_type`, `duration_seconds`, `target`; target must contain exactly
  `power_ftp_fraction` as a finite non-boolean number in 0–3.
- Rejected before any network/local export write: unsupported step types or extra fields,
  unsupported/missing/extra targets, non-finite or out-of-range targets, missing/non-positive
  durations, duration mismatch, invalid date, missing/ambiguous session-workout links,
  unconfirmed sessions, mismatched provenance/actionability, cross-rider or plan identity
  mismatch. There is no interpolation, midpoint substitution, interval invention, target
  dropping or rounding.
- Derived text (within KarooMCP/FIT limits):
  - `name`: `<source workout name> [draft/test-only]` (≤200 chars and FIT UTF-8 limit)
  - `description`: `TrainAIR draft/test-only (synthetic, non-actionable). p=<plan_id> v=<version> g=<generation_id> s=<session_key> w=<workout_id>`
  - `author`: `TrainAIR local prototype`
  - `steps`: exact converted steps above
- `source_hash` is a deterministic canonical SHA-256 hash over format version, plan/version/
  generation/session/workout identities, generation input hash, planned date, provenance,
  exact source steps and exact derived Karoo workout (including text and converted steps).
- The exact KarooMCP tool arguments are server-built:
  `{"workout": <derived workout>, "planned_date": <scheduled_date>, "confirm": true}`.

Current main emits one `synthetic_steady` step per workout. The mapper can faithfully carry
multiple exact `synthetic_steady` steps if sequential and matching the session duration; any
other step type/target is rejected.

## Local API

All endpoints keep the existing local API binding/Host/Origin/body protections.

- `GET /api/karoo/auth-status`
  Returns `{"configured": bool, "authorized": bool, "expires_at": ...}`. When unconfigured it
  returns configured/authorized false without a network call; other auth errors are safe.
- `GET /api/karoo/authorization-url`
  Returns `configured`, `authorization_url` and `redirect_uri`; never returns the bearer key.
- `GET /api/plans/{plan_id}/versions/{version_number}/workouts/{workout_id}/karoo-export-preview`
  Returns `{preview, last_known_export}`. Preview is server-derived and performs no KarooMCP
  network call. `last_known_export` is exact-current-source state if present, otherwise the
  latest last-known state for that version/workout with `matches_current_source: false`.
- `POST /api/plans/{plan_id}/versions/{version_number}/workouts/{workout_id}/karoo-export`
  Body must contain only `expected_revision`, `source_hash`, and `confirm: true`. Any extra key
  (including client workout/payload fields) is rejected as an invalid request shape. Missing or
  false/non-boolean confirmation returns `422 CONFIRMATION_REQUIRED`. A mismatched source hash
  returns `409 SOURCE_HASH_MISMATCH`. Only the current plan version is accepted (`409
  READ_ONLY_VERSION` for historical versions), stale generations return `409 GENERATION_STALE`,
  stale revisions return `409 conflict`, cross-rider/inconsistent ownership is rejected (403),
  and unsupported workouts are rejected (422) before adapter/network access. On a recorded
  export attempt (staged, failed or unknown, or in-flight sending) the endpoint returns `200`
  with the persisted latest state and updated plan summary, `idempotent_replay: true`, and no
  additional KarooMCP create call; a provider failure is represented as state, not a route
  crash.
- `POST /api/plans/{plan_id}/versions/{version_number}/workouts/{workout_id}/karoo-export-retry`
  Dedicated explicit retry path. Body must contain only `expected_revision`, `source_hash`,
  `confirm: true`, and `failed_export_id` (the latest failed attempt; missing returns `400
  FAILED_EXPORT_ID_REQUIRED`). Missing/not-true confirmation
  returns `422 CONFIRMATION_REQUIRED`; client-supplied workout/date/name/step/target fields are
  rejected as `400 invalid_request_shape`; a mismatched hash returns `409
  SOURCE_HASH_MISMATCH`; stale revision returns `409 conflict`; unsupported workouts,
  generation/version/ownership gates run before any write or network call. A new attempt
  requires the stored latest outcome to be definitively `failed`; otherwise `409
  KAROO_RETRY_NOT_FAILED` with zero KarooMCP calls (including `unknown`, `sending` and
  `staged`). Unknown outcomes include explicit guidance to check Hammerhead/Karoo before
  manual reconciliation. A retry attempt is persisted as a new row (`attempt_number` incremented,
  `retry_of_export_id` set to the failed attempt) before the call; previous attempts and
  receipts are never rewritten. Repeated retry requests for the same `failed_export_id`
  replay that existing retry attempt with `idempotent_replay: true` and no second MCP creation.
- Plan/version GET responses include `karoo_exports` last-known-state records as well as
  `latest_generation`; export and retry responses include `plan`, `current_version`,
  `latest_generation`, `karoo_exports`, `export` and `idempotent_replay`.

## Migrations 005-006 and export attempt state

`migrations/005_karoo_workout_exports.sql` adds `karoo_workout_exports` with foreign keys to
`saved_plans`, `plan_versions` and `plan_generations`, and stores:

- source identity: `export_id`, `plan_id`, `version_id`, `version_number`, `generation_id`,
  `rider_id`, `session_key`, `session_id`, `workout_id`, `source_hash`
- reviewed payload (`reviewed_payload` JSON = exact derived Karoo workout), `planned_date`,
  `provenance` (draft/synthetic/test-only)
- `status` in `sending`, `staged`, `failed`, `unknown`
- `confirmed_at`, `confirmed_revision`, `created_at`, `updated_at`
- `hammerhead_workout_id`, `receipt` (when returned)
- safe `error_code` / `error_message`

`migrations/006_karoo_export_retries.sql` upgrades the table so retries preserve history:

- existing 005 rows become `attempt_number = 1`, `retry_of_export_id = NULL`;
- the old unique source index is dropped and replaced by a partial unique index for one
  initial (non-retry) attempt per source identity, a partial unique index allowing at most one
  retry per `retry_of_export_id`, and a unique attempt number per source identity;
- each retry is a new row with an incremented `attempt_number` and `retry_of_export_id`
  pointing at the failed attempt; prior rows, payloads, receipts and error fields are untouched.

Existing data is preserved on migration; the schema uses optimistic revision checks. Writing a
new initial or retry attempt inserts the `sending` row and increments the plan revision
atomically before the remote call. On server/store restart, any remaining `sending` row is
marked `unknown` with safe manual-reconciliation guidance and is never automatically retried.

### Idempotency and complete export/retry state machine

States are `sending` (in-flight), `staged` (success), `failed` (definite safe provider/tool
failure) and `unknown` (timeout, ambiguous result, interrupted/in-flight recovery).

- No attempt -> explicit confirmed initial `POST .../karoo-export` -> new attempt
  (`attempt_number: 1`, `retry_of_export_id: NULL`, status `sending`) -> `staged` on success,
  `failed` on definite provider/tool failure, or `unknown` on timeout/ambiguous/unexpected
  outcome. Every transition stores a new receipt or safe error on that attempt.
- Exact repeat of the same reviewed source through the normal export endpoint replays the
  latest stored state for any outcome (`sending`, `staged`, `failed`, `unknown`) with
  `idempotent_replay: true` and **never calls KarooMCP again**. The repeat is accepted with
  either the latest attempt's confirmed revision or the current plan revision; any other stale
  revision is rejected. A failed attempt does not retry via the normal export endpoint.
- `failed` -> dedicated `POST .../karoo-export-retry` with a new explicit `confirm: true`,
  `expected_revision`, reviewed `source_hash` and required latest `failed_export_id` -> new
  attempt (`attempt_number` incremented, `retry_of_export_id` = failed attempt) -> `sending`
  -> `staged`, `failed` or `unknown`. Previous attempt rows and receipts remain stored.
- Exact repeat of the same retry request (same `failed_export_id`) replays the existing retry
  attempt (`idempotent_replay: true`) in any status without another MCP create. A later
  explicit retry after a failed retry must target the new latest failed attempt ID.
- `unknown`, `sending`/in-flight, and `staged`/succeeded attempts are never accepted by the
  retry endpoint: `409 KAROO_RETRY_NOT_FAILED` and zero MCP calls. `unknown` is never
  automatically retried; UI directs the rider to check Hammerhead/Karoo before manual
  reconciliation. An interrupted server restart converts `sending` -> `unknown`.
- Concurrent retry requests are serialized by the store transaction and partial unique
  indexes; only one new attempt row/MCP create can be created for one failed attempt. Normal
  export concurrency is likewise protected. A retry timeout/ambiguous provider result becomes
  `unknown` with no automatic retry, and subsequent retry requests for that retry attempt are
  blocked (or exact-replayed when using the same `failed_export_id`) with zero additional MCP
  calls.

## Web review UI

Each eligible generated draft workout card has a `Review and send to Karoo` action. The review
view shows:

- workout name, source name, planned date, session identity and plan/version/generation/
  session/workout identities;
- synthetic/test-only/draft/non-actionable provenance;
- every source step with exact duration and target (`power_ftp_fraction`), and the exact Karoo
  conversion and exact create arguments JSON;
- KarooMCP authorization state (authorized, not authorized with authorization link/recheck, or
  not configured);
- any existing last-known export state, explicitly labelled **last known export state** and
  "not a live synchronization check", with attempt number/retry parent when applicable;
- for a definitively failed last-known export, a separate explicit retry confirmation
  checkbox (`Confirm retry and send to Karoo`) that must be freshly checked for each attempt;
  the retry button remains disabled until ready, authorized and newly confirmed; previous
  attempts and receipts are stated as preserved;
- a required explicit confirmation checkbox and `Confirm and send to Karoo` button; the button
  is disabled until the review is ready, Karoo is authorized, and confirmation is checked;
- accessible status text for `idle`, `checking`, `ready`, `sending`, `staged`, `failed`, and
  `unknown`;
- success wording: `Staged on Karoo. Open Workouts on your Karoo and start it when ready.`
  along with a note that this is last known state and that the ride was not started, session
  not marked completed, and plan not made actionable.

No automatic retry is performed in the UI. A network interruption is shown as an unknown
outcome directing the rider to check Hammerhead/Karoo before manual reconciliation and saying
no automatic retry was attempted. `unknown`, `sending` and `staged` last-known states never
show the failed-retry control; `unknown` explicitly directs manual reconciliation. `staged`
state says no second remote create will be sent.

## Tests and verification evidence

Add `tests/trainair_engine/test_karoo_export.py` (Python/contract/API adapter coverage) and
`apps/web/src/KarooExportReview.test.jsx` (review UI coverage), plus migration expectation
updates for 005-006 and packaging smoke checks. Coverage includes:

- exact steady power/duration/date/identity/text/source-hash mapping and no flag/session-status
  mutation;
- unsupported steps/targets/missing durations/ambiguous links before network access;
- missing/false confirmation and client payload tampering;
- stale revision, stale generation, read-only/historical version, cross-rider ownership;
- MCP initialization, tool discovery/schema checks (including the actual KarooMCP 01444a1 tool
  schema snapshot fixture), default official-client transport bearer header, structured/text/
  malformed responses and sanitized transport errors; bounded auth expiry;
- authorization status/URL without secret leakage and unconfigured behavior;
- create success, provider failure, timeout/ambiguous outcome, persisted state, restart
  recovery and exact idempotent replay;
- explicit retry after definite failure creating a new attempt/receipt while preserving prior
  attempts; repeated/concurrent retry and in-flight repeats without duplicate creation;
  provider timeout during retry becoming unknown with no automatic retry; unknown/staged/
  in-flight retry blocking with zero MCP calls; missing required `failed_export_id`, stale
  revision, wrong source hash, missing confirmation and client-payload retry rejection;
- migration 005 -> 006 legacy data preservation, attempt/retry columns and direct partial
  unique-index duplicate rejection, and clean-wheel resource migrations 001-006;
- restart recovery of an interrupted in-flight retry row to `unknown` without automatic retry
  while preserving the prior failed attempt;
- review UI content, explicit confirmation, staged wording, failed/unknown/auth/configured-false/
  expiry-guard/network-error/replay/last-known states, explicit failed-retry confirmation and
  retry network/unknown guidance, PlanCalendar review/export wiring, multi-step exact steady
  mapping and XML/FIT length/ambiguous-link/provenance rejection tests.

Local verification evidence reported in the PR #70 body for the follow-up retry head (not rerun for this documentation-only PR):

- `env -u PYTHONPATH .../python -m pytest tests/trainair_engine docs/contracts/tests/test_contracts.py -q`
  -> **382 passed** (existing 335 Python/contract tests preserved, plus 47 Karoo export tests)
- `cd apps/web && npm test -- --run` -> **53 passed in 5 files** (existing 37 web tests preserved,
  plus 16 Karoo review/retry UI tests including PlanCalendar wiring)
- `cd apps/web && npm run build` -> Vite production build succeeded, 35 modules transformed
- `git diff --check` -> clean
- Clean wheel build + clean virtual environment install outside the checkout with `PYTHONPATH`
  unset + `scripts/clean_wheel_smoke.py` -> `clean-wheel smoke passed: 20 modules, resources,
  migrations 001-006, saved-plan generation (python 3.14.9)` (offline Karoo mapping exercised,
  no network/OAuth)
- Offline validation of the adapter's MCP tool discovery/schema check against the actual KarooMCP
  01444a1 tool schema snapshot fixture
  (`tests/trainair_engine/fixtures/karoo_mcp_tools_01444a1.json`) -> accepted
- Final merged head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`: GitHub
  verifies PR CI run `52532183997` successful and merge commit
  `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`. PR #70 body reports final
  independent exact-head review with no remaining findings, but that review is not independently
  verified: it is absent from GitHub's submitted reviews and review threads, and the only visible PR
  comment covers earlier head `3553f45…`. These reported results were not rerun for this
  documentation-only update; no live Karoo authorization or Hammerhead mutation was used for verification.

## Limitations

- No live TrainAIR-initiated Karoo/Hammerhead OAuth or staging call was executed for PR #70; adapter tests use
  fake MCP sessions and offline validation against the inspected KarooMCP 01444a1 schema.
- KarooMCP has no workout list/read API; TrainAIR only shows last known local export state.
- Only exact generated `synthetic_steady` power-fraction steps are supported. HR targets,
  warmup/cooldown/interval/free-ride steps, absolute power/HR/cadence/distance targets and
  fallback conversions are rejected fail-closed; no approved alternative conversion is defined.
- No Karoo update/delete, reconciliation, activity import, Strava, completion assessment,
  automatic plan adaptation, FIT/ZWO generation or fit-tool use.
- No production rules, authentication, multi-rider isolation or hosted operation is implemented;
  existing fail-closed actionability and loopback/Host/Origin protections are unchanged. The
  single-owner LAN controls are specified in `../requirements/Single_Rider_LAN_Supplement.md` and
  remain release blockers. Multi-rider isolation is Later.
- Only a definitively `failed` last-known outcome can be retried, through the dedicated
  endpoint and a fresh explicit confirmation; `unknown`, `sending` and `staged` outcomes are
  never retried and `unknown` requires manual Hammerhead/Karoo reconciliation. No automatic
  retry or automatic reconciliation exists because KarooMCP has no workout list/read API.

## Manual live-acceptance checklist for Eyup (not executed here)

Only run this after approving a live test; do not paste credentials into chat or commit them.

1. PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`.
   Confirm the current TrainAIR main, Eyup’s separate live-test approval, and KarooMCP main
   `01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55` (or re-verify its current SHA and tool schemas if it moved).
2. On the trusted LAN/HTTPS test host, configure KarooMCP's Hammerhead OAuth client and a
   long random MCP bearer key outside the repository; ensure TrainAIR's local API is still
   loopback-only and set `TRAINAIR_KAROO_MCP_URL` and `TRAINAIR_KAROO_MCP_API_KEY` only in
   that server process environment (not in the web app, command history, logs or fixtures).
3. Start KarooMCP and TrainAIR locally; verify `GET /api/karoo/auth-status` reports configured
   but not authorized; use `GET /api/karoo/authorization-url` / the review UI link to complete
   Hammerhead OAuth in a browser; verify status becomes authorized (and no key appears in UI,
   responses or logs).
4. Create/confirm a synthetic draft plan and generate a draft workout. Open `Review and send to
   Karoo` from that workout card. Verify the review shows exact source step, converted step,
   planned date, draft/test-only/synthetic provenance, exact payload, authorization state and
   no existing export.
5. Check the explicit confirmation box and click `Confirm and send to Karoo` once. Verify the
   UI reaches `Staged on Karoo. Open Workouts on your Karoo and start it when ready.` and
   displays the Hammerhead workout ID/receipt from the local API response.
6. On the Karoo, open Workouts and verify the workout appears on the planned date and is
   waiting for the rider to select and start it. Verify no ride started, the session status/RPE
   is unchanged, the plan did not become actionable, other workouts did not change and
   synthetic/test-only provenance is intact.
7. Reload the TrainAIR page and restart the local API (not LXC 108 unless separately
   authorized); reopen the review and verify `Last known export state` is `staged` with attempt
   identity and the wrapper says last known state (not synchronized).
8. Repeat the exact same confirmed export request; verify it returns/retains the existing
   export with no second Hammerhead workout creation. Also repeat the exact same retry request
   after a failed attempt and verify `idempotent_replay: true` with one new attempt only.
9. Verify safe failures separately if desired: missing config -> not configured; unauthorized
   OAuth -> safe failure without remote create; simulated provider failure -> `failed` state;
   confirm the UI offers only the dedicated retry checkbox/button and requires a fresh
   confirmation; simulate timeout/ambiguous provider result -> `unknown` state and manual
   Hammerhead/Karoo reconciliation guidance, no automatic retry, and no retry control.
10. Inspect local API/KarooMCP logs for absence of the bearer key and confirm no unexpected
    LXC or unrelated service changes occurred. Record the observed date, workflow result,
    Karoo UI confirmation and any follow-up findings. PR #70 is merged; issue #21 remains open
    until Eyup explicitly accepts the behavior.

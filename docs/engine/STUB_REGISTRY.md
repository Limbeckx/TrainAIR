# Stub registry

Every executable stub in this repository is registered below. None is production storage, clinical logic, completed adaptation, or a production/live provider integration.

## 1. InMemorySyntheticStore

- **Purpose:** exercise narrow rule-set and plan storage ports with synthetic, rider-scoped records.
- **Location:** `src/trainair_engine/in_memory.py`; interfaces in `src/trainair_engine/ports.py`.
- **Limitations:** process-local, volatile, no persistence, no authentication/authorization system, no shared-record support, no concurrency or audit guarantees. Rider isolation is a working assumption, not a completed security design.
- **Intended replacement:** a reviewed storage adapter selected through the same ports, with authorization, encryption, retention, audit and privacy controls decided separately.
- **Owner:** TrainAIR engineering maintainer (Eyup to assign a named owner before release).
- **Review cadence:** at every engine/storage design review and before any real-rider deployment.
- **Removal criteria:** replace with the approved persistent storage implementation and remove this adapter and its synthetic-only tests; do not present it as production storage.

## 2. Placeholder assessment behavior

- **Purpose:** represent the retained start and week-8 FTP assessment choices without implementing a test protocol.
- **Location:** `src/trainair_engine/engine.py` (`_assessments`) and the `assessments` arrays in `docs/engine/rules/`.
- **Limitations:** placeholders only; no maximal test, screening, safety wording, FTP estimation, history update or automatic FTP replacement. External qualified review is required.
- **Intended replacement:** a qualified-review protocol and screening design, followed by an explicit assessment contract and application workflow.
- **Owner:** TrainAIR product owner with a qualified sports-medicine reviewer to be assigned.
- **Review cadence:** before clinical wording or real-rider use; at every requirements review until resolved.
- **Removal criteria:** remove placeholders only after an approved assessment protocol and contract replace them; never convert placeholders into automatic FTP updates.

## 3. Pending-only adaptation placeholder

- **Purpose:** demonstrate that missed-session, illness and pain fixtures cannot mutate an approved plan automatically.
- **Location:** `src/trainair_engine/adaptation.py`.
- **Limitations:** returns only a pending marker/proposal shape. It does not implement clinical escalation, safety blocking, rescheduling rules, rider UI, authorization, audit or approved-plan mutation.
- **Intended replacement:** a separate plan-change proposal workflow using the existing proposal contract, with rider confirmation and qualified safety review.
- **Owner:** TrainAIR engineering maintainer with product/safety review to be assigned.
- **Review cadence:** at every adaptation or feedback workflow review and before release to other riders.
- **Removal criteria:** replace with the reviewed proposal workflow and remove the placeholder after tests prove pending proposals have no approved effect before rider confirmation.

## 4. Synthetic planner fixture behavior

- **Purpose:** exercise deterministic planner mechanics without supplying production training rules.
- **Location:** `docs/engine/rules/test-fixtures/` and synthetic fixtures in `tests/trainair_engine/`.
- **Limitations:** all numeric values are synthetic and test-only; they are not training guidance, research conclusions or approved defaults. They cannot activate the production draft.
- **Intended replacement:** reviewed, versioned rule sets with approved values and explicit activation workflow; synthetic fixtures should remain only for tests.
- **Owner:** TrainAIR engineering maintainer.
- **Review cadence:** at every rule-set change and before any production activation proposal.
- **Removal criteria:** remove test-only activation from the core after an approved production rule-set workflow exists; retain synthetic fixtures only as tests.

## 5. SQLiteSingleRiderStore

- **Purpose:** local single-rider persistence for actual onboarding submissions, planning requests,
  scheduling results, rider decisions, saved plans and retained plan versions (current mutable for
  decisions until superseded; earlier versions immutable/read-only), manual session status/RPE
  feedback per confirmed placement (migration 003), append-only plan generations for
  confirmed-placement resolved-slot draft workouts (migration 004), and per-workout Karoo
  export attempt/retry state for explicit test-only draft staging (migrations 005-006); replaces the stateless
  runtime-fixture behaviour of the prototype.
- **Location:** `src/trainair_storage.py`; interfaces in `src/trainair_engine/ports.py`
  (`SavedPlanStore`); numbered migrations in `migrations/` include `001_initial.sql`,
  `002_indexes.sql`, `003_session_feedback.sql`, `004_plan_generations.sql`, and
  `005_karoo_workout_exports.sql`, and
  `006_karoo_export_retries.sql`; the generation builder is `src/trainair_generation.py`, the
  KarooMCP adapter is `src/trainair_karoo_export.py`, and the application service is
  `src/trainair_plans.py`.
- **Limitations:** single-rider local mode only; no authentication/authorization, encryption,
  multi-rider isolation, backup automation, retention/deletion policy, audit log or cross-process
  write coordination beyond SQLite locking/optimistic revision checks. Rider-only notes are
  deliberately excluded. Local OS file access is the only access control. Generated drafts are
  stored as append-only prototype records whose engine output is synthetic/test-only and
  non-actionable, not an approved training plan; runtime `ready_for_engine` and production numeric
  rules remain gated, and there is no activity import/matching, automatic completion, training-load,
  progression or automatic/production adaptation behavior. Draft generations become stale after
  scheduling-decision changes, not after status/RPE feedback alone; earlier versions and their
  generations are read-only. Migrations 005-006 store last-known Karoo export attempts and
  explicit failed-retry history for one-workout staging; this is not a synchronization ledger because KarooMCP has no workout
  list/read API, `sending` rows recovered after an API/store restart become `unknown` without
  automatic retry, and only definitively `failed` attempts can be retried with fresh confirmation
  while retaining prior attempts/receipts.
- **Intended replacement:** for the current milestone, reviewed owner-scoped persistence for the
  authenticated single-owner LAN deployment with account recovery, encryption, retention/deletion,
  tested backup/restore, monitoring and audit controls before real data. Cross-rider tenancy is a
  Later replacement decision, not current scope.
- **Owner:** TrainAIR engineering maintainer (Eyup to assign a named owner before release).
- **Review cadence:** at every storage/API/security design review and before any real-rider or
  multi-rider deployment.
- **Removal criteria:** replace with the approved persistent storage implementation and remove this
  local single-rider adapter after migration/export and security review; keep SQLite/temp-database
  tests for migration and adapter conformance.

## 6. KarooMCP export adapter (explicit staging prototype)

- **Purpose:** stage one reviewed generated draft/test-only workout on a rider's Karoo through
  KarooMCP's official MCP Streamable HTTP tools after explicit rider confirmation, preserving
  TrainAIR's provenance/actionability boundaries and recording minimal last-known export state.
- **Location:** `src/trainair_karoo_export.py` (configuration, official Python MCP client adapter,
  pure mapping/validation, source hash); service/storage integration in `src/trainair_plans.py`,
  `src/trainair_storage.py`, and `migrations/005_karoo_workout_exports.sql` +
  `migrations/006_karoo_export_retries.sql`; endpoints in
  `apps/web/local_api.py`; review UI in `apps/web/src/KarooExportReview.jsx` and
  `PlanCalendar.jsx`; design/security/mapping/acceptance details in `docs/engine/KAROO_EXPORT.md`.
- **Limitations:** prototype external integration, not production. No live TrainAIR-initiated OAuth or live
  Hammerhead staging/playback was executed for PR #70; earlier KarooMCP OAuth evidence does not prove
  TrainAIR staging or playback. Tests use a fake adapter/session and offline
  validation against KarooMCP main `01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55`
  (CI run 51803722738 success). Only `hammerhead_auth_status`,
  `hammerhead_authorization_url`, and `hammerhead_create_workout` are supported. Only exact
  generated `synthetic_steady` power-fraction steps map; all other steps/targets/durations fail
  closed. No update/delete/list/reconciliation/activity import/Strava/completion/adaptation,
  FIT/ZWO generation, automatic retry, or client-supplied workout payloads. Only a definitively
  `failed` last-known outcome can use a separate explicit retry with fresh confirmation and a new
  attempt/receipt; `unknown`, `staged` and in-flight outcomes never use the retry path. KarooMCP has
  no workout list/read API, so UI shows last known export state, not "synchronized"; timeout or
  ambiguous results are `unknown` and direct the rider to check Hammerhead/Karoo before manual
  reconciliation. Requires
  server-side `TRAINAIR_KAROO_MCP_URL`/`TRAINAIR_KAROO_MCP_API_KEY` on a trusted LAN/HTTPS
  connection; no key is exposed to web clients, logs, responses, errors, fixtures or repository.
- **Intended replacement:** reviewed production device-export contract and authorization model,
  approved broader target conversions, live acceptance evidence, and an independent second
  head-unit adapter; keep the current adapter prototype-only until those gates are satisfied.
- **Owner:** TrainAIR engineering maintainer with product/security review to be assigned.
- **Review cadence:** at every device-export/security design review, KarooMCP schema change,
  before any real-rider Karoo workflow, and before release.
- **Removal criteria:** replace with the approved device-independent export contract and
  reviewed production integration; retain adapter boundary tests without presenting this
  prototype adapter as a production integration.

## Planned registrations for the LAN milestone, not implemented

- **Authentication/session boundary:** register the selected owner bootstrap, sign-in/sign-out, recovery, secure-cookie, CSRF, expiry and revocation implementation before coding. Record its limitations, intended production replacement, named owner, security review, and removal criteria.
- **Reverse-proxy/deployment adapter:** register the approved HTTPS same-origin LAN configuration, Host/Origin validation, firewall, secret injection, health checks, rollback, and KarooMCP callback coordination before deployment. Direct ports `4173`/`8787` must not be exposed and local loopback defaults must remain separate.

These are planned registration entries, not claims that executable authentication or deployment stubs already exist.

The register owner, final review cadence and removal approval remain open under O11/NFR-STUB-01. Assign a named owner before release.

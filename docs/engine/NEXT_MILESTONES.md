# Prioritized next milestones

**Status:** planning note only. No new numeric training, activity-matching, completion, or
actionability rules are approved by this document. Existing prototype output remains synthetic /
test-only and non-actionable; runtime `ready_for_engine` remains gated. Each milestone needs its own
reviewed issue/PR with tests and explicit product/qualified-review evidence where applicable.

## Current verified baseline (main after PR #68 plus explicit KarooMCP staging branch)

- Single-rider local SQLite persistence (migrations 001–006), saved plans, rider decisions, retained
  version history, and session-feedback carry-forward.
- Manual session status (`scheduled`/`completed`/`skipped`/`missed`) and optional RPE 1–10 for confirmed
  calendar placements; this is not activity-matched completion.
- Confirmed-placement resolved-slot draft generation through `ValidatedEngine`, saved as append-only
  plan generations and shown on confirmed calendar dates as draft/test-only/non-actionable output.
- Packaged contract schemas/examples, rule schemas/fixtures, engine fixtures, and migrations in the
  installed wheel/sdist (`trainair_resources`), verified by clean-wheel CI on Python 3.11/3.12.
- Explicit rider-confirmed KarooMCP staging of one generated draft workout (`trainair_karoo_export`,
  migrations 005-006 `karoo_workout_exports` attempts, review UI and five local API endpoints) using KarooMCP main
  `01444a1…` verified on 2026-12-29. Only exact `synthetic_steady` power-fraction steps map; no live
  OAuth/Hammerhead staging/playback acceptance has been executed yet. Existing draft/actionability/
  production gates are unchanged. See `KAROO_EXPORT.md` (including the separate manual acceptance
  checklist for Eyup).

### Open follow-up from Karoo staging

- **Manual live acceptance:** run Eyup's approved checklist against KarooMCP on a trusted LAN/HTTPS
  host with server-side credentials; verify staged workout appears in Karoo Workouts awaiting rider
  selection/start, no ride/session/plan side effects, last known state survives restart, and exact
  replay does not create a second Hammerhead workout. Also verify a definite `failed` export
  requires a fresh UI/API confirmation for the dedicated retry path, records a new attempt/receipt,
  and that repeated/concurrent retries and `unknown`/`staged`/in-flight outcomes never duplicate
  or auto-retry Hammerhead creation. Do not claim live playback/import until
  demonstrated.
- **Broader target/step decisions:** HR/cadence/distance/absolute-power targets and non-steady step
  types remain fail-closed; any future conversion requires explicit product/qualified-review decisions
  and tests, never silent midpoint/drop behavior.
- **Second adapter proof:** demonstrate another head-unit adapter behind the same device-independent
  export boundary without changing prescription logic before closing US-022/#22.

## Priority 1 — FIT import foundation

- **Scope:** ingest explicit FIT activity files into the existing `activity` contract shape with
  source metadata, deterministic parsing boundaries, duplicate/import error handling, and synthetic
  fixtures/tests.
- **Non-goals:** no automatic session matching, completion scoring, training-load calculation, or
  numeric rules; FIT profile/capability details require external validation where applicable.
- **Exit evidence:** contract-valid imported activities, file/parser error diagnostics, no changes to
  saved-plan/generation behavior, and API/UI paths that keep rider data local.

## Priority 2 — Explicit manual activity matching

- **Scope:** present candidate activities to the rider and store only explicit rider-confirmed or
  rejected matches using `activity-match` pending/confirmed semantics; support manual selection and
  unmatch/rematch decisions with rider ownership checks.
- **Non-goals:** do not invent automatic matching tolerances, ranking weights, or thresholds; do not
  treat candidate matches or manual session status as confirmed completion.
- **Exit evidence:** rider-confirmed match records tied to the same rider/plan/session, pending
  candidates cannot confirm themselves, and one-to-one/ambiguity behavior is explicitly decided and
  tested before enabling automatic candidates.

## Priority 3 — Completion-rule decisions

- **Scope:** obtain explicit product decisions for completion definition, thresholds, manual
  overrides, skipped/missed handling, and partial-activity behavior against the
  `completion-assessment` contract and `confirmed_match` prerequisite.
- **Non-goals:** no invented completion percentages/durations/load rules or automatic progression,
  missed-session stacking, adaptation, or plan mutation before approved decisions.
- **Exit evidence:** recorded decisions and approved rule values/traceability, contract and boundary
  tests, and fail-closed behavior for unconfirmed matches or missing rules.

## Priority 4 — Local data and release hardening

- **Scope:** local backup/restore verification, retention/deletion/support-access procedures, local
  containment controls, and reproducible release artifacts/checks around the clean-wheel packaging
  baseline.
- **Non-goals:** no claim of production storage, hosted operations, multi-rider isolation, or
  privacy/legal approval; those remain gated below.
- **Exit evidence:** documented and tested backup/restore and deletion procedures, local release
  verification, and no weakening of loopback-only binding, Host/Origin checks, optimistic revisions,
  or fail-closed actionability.

## Priority 5 — Hosted production gates

- **Scope:** authentication/account recovery, enforced multi-rider isolation/authorization, hosted
  persistence with encryption/retention/deletion, backup/monitoring, deployment security, and
  operational support.
- **Non-goals / blockers:** production numeric training rules, safety screening/clinical clearance,
  privacy/legal approvals, production actionability activation, and real-rider use remain blocked
  until the owned approvals in `REAL_USER_PILOT_READINESS.md` (Gates A/B/C and B01–B17) are satisfied.
- **Exit evidence:** approved architecture/security/privacy/safety evidence and tests; no pilot or
  real-rider data collection is implied by this milestone note.

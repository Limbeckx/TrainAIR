# Prioritized next milestones

**Status:** planning note only. No new numeric training, activity-matching, completion, or
actionability rules are approved by this document. Existing prototype output remains synthetic /
test-only and non-actionable; runtime `ready_for_engine` remains gated. Each milestone needs its own
reviewed issue/PR with tests and explicit product/qualified-review evidence where applicable.

## Current baseline (main after merged PR #70; evidence boundaries below)

- TrainAIR `main` is `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`. PR #70 final feature head is `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`.
- Single-rider local SQLite persistence (migrations 001-006), saved plans, rider decisions, retained
  version history, and session-feedback carry-forward.
- Manual session status (`scheduled`/`completed`/`skipped`/`missed`) and optional RPE 1-10 for
  confirmed calendar placements; this is not activity-matched completion.
- Confirmed-placement resolved-slot draft generation through `ValidatedEngine`, saved as append-only
  plan generations and shown on confirmed calendar dates as draft/test-only/non-actionable output.
- Packaged contract schemas/examples, rule schemas/fixtures, engine fixtures, and migrations in the
  installed wheel/sdist (`trainair_resources`). PR #70 body reports clean-wheel smoke with migrations 001-006.
- Explicit rider-confirmed KarooMCP staging of one generated draft workout (`trainair_karoo_export`,
  migrations 005-006 `karoo_workout_exports` attempts, review UI and five local API endpoints) using
  KarooMCP main `01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55`. Only exact `synthetic_steady` power-fraction steps map. KarooMCP FIT/HR
  capability does not expand TrainAIR's current mapping.
- PR #70 body reports 382 Python/contract tests, 53 web tests, a successful web build, CI run
  `52532183997`, clean-wheel smoke, and final exact-head review. The merge commit, feature head,
  and successful PR/main CI runs are verified in GitHub. The reported final-head review is **not
  independently verified**: it is absent from GitHub's submitted reviews and review threads, and
  the only visible PR comment covers earlier head `3553f45…`. These reported results were not
  rerun for this documentation update.
- No live TrainAIR-initiated Karoo/Hammerhead OAuth or workout staging/playback acceptance has been
  executed for PR #70. Earlier KarooMCP OAuth success does not prove current TrainAIR workout creation
  or playback. Existing draft/actionability/production gates are unchanged. See `KAROO_EXPORT.md`.

### Open follow-up from Karoo staging

- **Manual live acceptance:** only after Eyup's separate approval, run the checklist against KarooMCP
  on a trusted LAN/HTTPS host with server-side credentials. Verify the staged workout appears in Karoo
  Workouts awaiting rider selection/start, with no ride/session/plan side effects, last known state
  survives restart, and exact replay does not create a second Hammerhead workout. Verify a definite
  `failed` export requires fresh UI/API confirmation for dedicated retry, records a new attempt/receipt,
  and repeated/concurrent retries and `unknown`/`staged`/in-flight outcomes never duplicate or
  auto-retry Hammerhead creation. Do not claim live playback/import until demonstrated.
- **Broader target/step decisions:** HR/cadence/distance/absolute-power targets and non-steady step
  types remain fail-closed. Any future conversion requires explicit product/qualified-review decisions
  and tests, never silent midpoint/drop behavior.
- **Second adapter proof:** demonstrate another head-unit adapter behind the same device-independent
  export boundary without changing prescription logic before closing US-022/#22.
- **Issue acceptance:** #20 awaits live Karoo acceptance and approved production targets; #21 remains
  open until Eyup accepts the merged behavior; #22 awaits second-adapter proof.

## Priority 1 - Single-owner home-LAN foundation

- **Scope:** approve the architecture and threat model for one authenticated owner on the home LAN
  from an LXC/VM. Implement owner bootstrap/registration, sign-in/sign-out, recovery, protected
  sessions, secure cookies, CSRF protection, and no anonymous data access. Provide production manual
  onboarding without synthetic runtime identities.
- **Deployment:** use an HTTPS reverse proxy with same-origin frontend/API traffic, validated
  Host/Origin, LAN-only firewall, and no direct exposure of ports `4173` or `8787`. Keep local
  development loopback-only. Coordinate KarooMCP `HAMMERHEAD_PUBLIC_BASE_URL` and the exact Hammerhead
  HTTPS callback; TrainAIR authentication remains distinct from Hammerhead OAuth.
- **Data and operations:** specify encryption, tested backup/restore, retention/deletion, audit
  logging, monitoring, incident response, rollback, and support ownership before real data.
- **Desktop scope:** web/LAN is the current-milestone overlay only. The original US-001 web-and-desktop
  profile criterion and US-041 core-workflows-on-both-target-clients criterion remain visible as
  deferred/open criteria in the story records. Desktop priority, packaging, operating systems, and
  timing are undecided; this milestone does not choose them.
- **Non-goals:** no multi-rider tenancy, internet exposure, disabled Host/Origin checks, real data
  before Gate A, or actionable plans before Gate B. The pure engine remains network- and
  authentication-independent.
- **Exit evidence:** Eyup-approved architecture/threat model, account and authorization tests,
  production onboarding evidence, HTTPS/deployment and rollback tests, restore/deletion evidence,
  operations runbook, and the single-rider LAN acceptance checklist. See
  `../requirements/Single_Rider_LAN_Supplement.md`.

## Priority 2 - FIT import foundation

- **Scope:** after the LAN security foundation, ingest explicit FIT activity files into the existing
  `activity` contract shape with source metadata, deterministic parsing boundaries, duplicate/import
  error handling, and synthetic fixtures/tests.
- **Non-goals:** no automatic session matching, completion scoring, training-load calculation, or
  numeric rules; FIT profile/capability details require external validation where applicable.
- **Exit evidence:** contract-valid imported activities, file/parser error diagnostics, no changes to
  saved-plan/generation behavior, and API/UI paths that preserve rider ownership and approved
  deployment boundaries.

## Priority 3 - Explicit manual activity matching

- **Scope:** present candidate activities to the rider and store only explicit rider-confirmed or
  rejected matches using `activity-match` pending/confirmed semantics; support manual selection and
  unmatch/rematch decisions with rider ownership checks.
- **Non-goals:** do not invent automatic matching tolerances, ranking weights, or thresholds; do not
  treat candidate matches or manual session status as confirmed completion.
- **Exit evidence:** rider-confirmed match records tied to the same rider/plan/session, pending
  candidates cannot confirm themselves, and one-to-one/ambiguity behavior is explicitly decided and
  tested before enabling automatic candidates.

## Priority 4 - Completion-rule decisions

- **Scope:** obtain explicit product decisions for completion definition, thresholds, manual
  overrides, skipped/missed handling, and partial-activity behavior against the
  `completion-assessment` contract and `confirmed_match` prerequisite.
- **Non-goals:** no invented completion percentages/durations/load rules or automatic progression,
  missed-session stacking, adaptation, or plan mutation before approved decisions.
- **Exit evidence:** recorded decisions and approved rule values/traceability, contract and boundary
  tests, and fail-closed behavior for unconfirmed matches or missing rules.

## Priority 5 - Local data and release hardening

- **Scope:** retain local backup/restore verification, retention/deletion/support-access procedures,
  local containment controls, and reproducible release artifacts/checks around the clean-wheel
  packaging baseline. LAN-specific controls remain in Priority 1 rather than being replaced by this
  local milestone.
- **Non-goals:** no claim of production storage, hosted operations, multi-rider isolation, or
  privacy/legal approval.
- **Exit evidence:** documented and tested backup/restore and deletion procedures, local release
  verification, and no weakening of loopback-only binding, Host/Origin checks, optimistic revisions,
  or fail-closed actionability.

## Priority 6 - Later multi-rider and internet production gates

- **Scope:** only after Gate C, evaluate multiple rider accounts, enforced cross-rider
  isolation/authorization, hosted persistence with encryption/retention/deletion, backup/monitoring,
  internet deployment security, public threat modeling, and operational support.
- **Non-goals / blockers:** apply Gate A before real data, Gate B before actionable plans, and Gate C
  before multi-rider or internet expansion. Production numeric training rules, safety
  screening/clinical clearance, privacy/legal approvals, and production actionability activation
  remain blocked until their owned approvals in `REAL_USER_PILOT_READINESS.md` (Gates A/B/C and
  B01-B17) are satisfied. No pilot or real-rider data collection is implied by this milestone note.
- **Exit evidence:** approved architecture/security/privacy/safety evidence and tests, plus separate
  Eyup approval for multi-rider or internet expansion.

## Open product decisions before requirements mutation

- Whether the first real pilot is only the existing 8-week `raise_ftp` slice or retains all four goals
  and 8/12-week options. Current contracts remain unchanged.
- Whether public registration closes after owner bootstrap.
- Desktop priority, packaging, operating systems, and timing relative to web/LAN; no sequence is selected.
- Strava manual-sync-first scope, terms, privacy, retention, rate limits, caching, and triggers.
  Automatic every-open sync remains unimplemented.
- Named qualified reviewers, retention periods, support ownership, and Gate A/B acceptance evidence.
- Ratification of merged PR #70 and whether #37 should be reopened because its earlier closure comment
  required Eyup's explicit approval.
- Local verification and correction of the requirements DOCX header/document-control discrepancy, and
  a complete update of `REAL_USER_PILOT_READINESS.md` with the single-owner LAN option.

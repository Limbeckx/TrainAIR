# TrainAIR V1 data contracts

Draft V1 data contracts for the cycling training app. These remain **schema and documentation drafts**. The deterministic-engine foundation PR adds a pure Python implementation and proposed contract revisions; it is not a production application.

- Contract versions: `0.1.0-draft` for remaining draft contracts; `engine-input` `0.3.0-draft`; `planning-request` `0.4.0`; `scheduling-result` `0.2.0`; saved local persistence contracts `saved-plan` `0.1.0` and `plan-version` `0.1.0`; manual session feedback `session-feedback` `0.1.0`
- Schema dialect: JSON Schema 2020-12
- Scope: 18 schema files (the four draft-only schemas `activity`, `activity-match`, `completion-assessment`, and `rider` are contract fixtures/tests not loaded in the 14-schema runtime validator registry `trainair_contracts.CONTRACTS`), synthetic examples, documentation, and contract tests
- Source scope: the 45 user stories in the supplied file and TrainAIR issues #1–#45
- Requirement traceability: IDs supplied by the user stories and their issue bodies

## Source documents

- `docs/requirements/Cycling_Training_App_Requirements_v2.docx`: supplied requirements. Earlier repository
  documentation reports a version 2.5 header dated 27 December 2026, including the daily availability
  and structured training experience follow-up, section 8.4 saved plans/version history, section 8.5
  manual session status and RPE, and section 8.6 draft generation from confirmed placements, while its
  document-control table stops at version 2.4 as “Current working draft”. The binary was **not
  independently extracted during this documentation pass**, so those reported details and the
  header/control-table discrepancy remain unverified. No corrected version is asserted and the DOCX is
  unchanged; local binary verification and any correction require separate approval.
- `docs/user-stories/Cycling_Training_App_User_Stories_v1.md`: supplied user stories,
  version 1.0 dated 26 December 2026.
- TrainAIR issues #1–#45: matching issue copies of the user stories.

Earlier repository documentation reports that the requirements DOCX and user-story file are available and
that all 82 requirement references in the 45 stories were checked against the DOCX: D01–D15, the four
NFR IDs, O01–O13, and every cited section are present. Those checks are historical reported evidence,
not independently repeated binary verification in this pass. The document remains a working draft;
proposed, open, and externally validated items are not confirmed requirements.

No contradiction has been silently resolved. Open source details remain listed below and in schema `x-open-points`.

The current deployment scope and open product decisions are recorded in
`../requirements/Single_Rider_LAN_Supplement.md`. JSON Schema contracts describe data shape; they do
not implement owner authentication, account recovery, sessions, or authorization.

## Status vocabulary

- `confirmed`: scope explicitly decided in the supplied source.
- `confirmed-with-open-detail`: scope decided, implementation details remain open.
- `working-assumption`: used for drafting but not confirmed.
- `proposed`: retained for drafting, not approved.
- `open`: not implementation-ready.
- `external-validation`: official terms, device specifications, or qualified professional review are required.

`x-status` and `x-open-points` are contract metadata, not runtime validation keywords. A field being present in a schema does not mean its requirement is approved.

## Common conventions

- Every schema declares `$schema: https://json-schema.org/draft/2020-12/schema`. Remaining foundations contracts use `x-contract-version: 0.1.0-draft`; the revised engine input uses `engine-input: 0.3.0-draft`, and the approved application scheduling contracts use `planning-request: 0.4.0` and `scheduling-result: 0.2.0`.
- Every schema has an `$id` under `https://schema.trainair.local/`; these are document identifiers, not published HTTP resources. Tests resolve them through an in-memory registry.
- **Absent values are represented by omission, not `null`.** Do not mix the two without revising this convention.
- Timestamps are ISO 8601 UTC values ending in `Z`; dates use ISO 8601 `YYYY-MM-DD`.
- Units are explicit in field names, including `duration_seconds`, `duration_minutes`, `distance_meters`, and `elevation_meters`.
- Identifiers use synthetic lowercase UUID-like values in examples. The identifier pattern is `proposed`; generation and format are not decided.
- `rider_id` uses `confirmed-with-open-detail`: the authenticated-owner boundary is confirmed, while identifier format/generation and authorization implementation remain open.
- Cross-record equality of `rider_id`, `confirmer_rider_id`, session, and activity ownership must be enforced by application boundaries. JSON Schema alone cannot enforce those relationships or account recovery.
- Canonical workouts, planned sessions, imported activities, matches, completion assessments, feedback, and plan-change proposals are separate contracts.

## Contract traceability

Requirement IDs below come from the supplied user stories and matching issue metadata. `Section` and `O` references are source labels whose original DOCX text still needs source review.

| Schema | Purpose | Requirement IDs from issue bodies | User stories / issues |
|---|---|---|---|
| `rider.schema.json` | Rider identity, profile metadata, age eligibility | D01, D02, D13, NFR-SEC-01, O01 | US-001/2/3 — #1, #2, #3 |
| `onboarding-submission.schema.json` | Import-first values, rider corrections, confirmation | D03, D12, D14, Sections 7.1–7.5, O02, O12 | US-004–US-011 — #4–#11 |
| `goal.schema.json` | Four-way goal union; non-event 8/12 weeks | D03, D12, Section 6, Section 7.1, O03 | US-005–US-007, US-014–US-017 — #5–#7, #14–#17 |
| `engine-input.schema.json` | Structured deterministic input envelope; optional `resolved_slots`/`planning_reference` for draft generation | D05, D06, Sections 7.2–7.5, NFR-MOD-01, NFR-ENG-01, O02/O09/O12 | US-008–US-012, US-037/39 — #8–#12, #37, #39 |
| `engine-output.schema.json` | Structured plan output, diagnostics, determinism requirement | D03–D06, Section 6, Section 8, NFR-MOD-01, O03 | US-012–US-018 — #12–#18 |
| `training-session.schema.json` | Planned calendar session and version reference | D04, D10, Section 9, Section 8.1, Section 12, NFR-MOD-01, O04 | US-013, US-019, US-029, US-036 — #13, #19, #29, #36 |
| `structured-workout.schema.json` | Device-independent ordered workout steps | D04, D07, Sections 9/9.1/10, NFR-MOD-01, O08 | US-019–US-022 — #19–#22 |
| `activity.schema.json` | Shared imported/manual activity with source metadata | D08, D09, D15, Section 4.2, O05/O06/O07 | US-023–US-028 — #23–#28 |
| `activity-match.schema.json` | Candidate versus rider-confirmed match | D08, D09, O05 | US-025–US-026 — #25–#26 |
| `completion-assessment.schema.json` | Assessment using a confirmed match and explicit rules | D10, O04 | US-029 — #29 |
| `rider-feedback.schema.json` | Distinct RPE, pain, illness, reschedule reports | D04, D11, Sections 8/8.1, O12 | US-030–US-035 — #30–#35 |
| `plan-change-proposal.schema.json` | Pending/confirmed/rejected adaptation before approval | D04, D11, Sections 8/8.1/12 | US-032–US-036 — #32–#36 |
| `engine-rule-set.schema.json` | Versioned rule-set envelope and editable-field metadata | D06, NFR-ENG-01, O09 | US-037–US-040 — #37–#40 |
| `planning-request.schema.json` | Approved versioned availability/planning request | D03, D12, Section 7, US-004/010 | AV-01–AV-10; PR #54 approval |
| `scheduling-result.schema.json` | Application scheduling conflict/rider-confirmation result and invariants | D04, D12, NFR-MOD-01, US-010/012/034 | AV-03, AV-05–AV-10; PR #54 approval |
| `saved-plan.schema.json` | Saved single-rider plan record with status, timestamps, rule-set reference and version summaries | D04, D10, Section 12, US-036, US-041; issue #61 | US-036, US-041 |
| `plan-version.schema.json` | Validated saved-plan version snapshot; current version mutable for decisions until superseded, earlier versions immutable/read-only | D04, D10, D12, US-036, US-041; issue #61 | US-036, US-041 |
| `session-feedback.schema.json` | Manual rider-reported session status (`scheduled`/`completed`/`skipped`/`missed`) and optional RPE 1–10 per confirmed placement; not activity-matched completion | D04, D10, Section 8.5, US-029, US-030; issue #63 | US-029, US-030 |

Cross-cutting modular and security boundaries also trace to US-041–US-045 / #41–#45: D02, D04, NFR-SEC-01, NFR-STUB-01, NFR-MOD-01, Section 11, and O10/O11/O13 as supplied by those issues.

## Deliberate boundaries

### Goals

`goal.schema.json` permits exactly `event`, `raise_ftp`, `get_fit`, and `ride_farther`. `get_faster` is invalid. Non-event goals require `duration_weeks` equal to `8` or `12`; event goals do not use that field. Event fields remain proposed/open.

### Onboarding

`onboarding-submission.schema.json` keeps `imported_values` and `rider_corrections` separate. A confirmed submission requires `confirmed_at`; this does not represent plan approval.

### Engine and workouts

The engine contracts contain no UI or Karoo-export fields. `engine-output.schema.json` states the determinism requirement: **identical engine input and rule-set version produce identical engine output**. The deterministic-engine foundation PR implements the pure engine separately; no production training rules are activated.

`structured-workout.schema.json` is canonical and device-independent. It contains no Karoo export result or error. Official Karoo/FIT/ZWO capabilities, conversion rules, and transfer behavior require external validation.

Workout duration, distance, and target representations remain proposed/open; this draft does not require a duration-based step or exactly one target per step.

### Activities, matches, and completion

`activity.schema.json` supports source-specific metadata for Strava, head-unit, FIT upload, and manual sources. Its optional `sync_request` represents an app-open attempt over the last 14 days; Strava terms, capabilities, and failure behavior require external validation. Head-unit/FIT feasibility also requires validation.

`activity-match.schema.json` separates candidate state from rider confirmation. A pending match has no confirmer or confirmation timestamp. A confirmed match requires both. Candidate creation eligibility is a proposed snapshot rule; runtime must enforce it and verify that the confirmer and all referenced records belong to the same rider.

`completion-assessment.schema.json` embeds a `confirmed_match` constrained to `confirmation_status: confirmed` and requires `completion_rules`. It does not define completion thresholds, manual overrides, or skipped-session behavior.

### Feedback and adaptation

`rider-feedback.schema.json` keeps RPE, pain, illness, and reschedule as distinct variants. RPE scale/load calculations are open. Clinical wording and escalation require qualified review.

`plan-change-proposal.schema.json` supports `pending`, `confirmed`, and `rejected`. A pending proposal cannot carry confirmation/rejection timestamps and cannot create an approved plan version. Applying a proposal requires future runtime authorization and rider confirmation; no approved-plan mutation is implemented here.

### Engine rule sets and security

`engine-rule-set.schema.json` is an envelope, not a training-rule implementation. Rule contents, validation, versioning, rollback, and activation approval remain working assumptions/open. Editing UI, roles, permissions, and approval flow are deferred. Its draft `ownership_type` distinguishes rider-owned from shared envelopes; `rider_id` is required for rider-owned records and omitted for shared records, without deciding the final sharing or authorization model.

Ownership and authorization metadata do not constitute a completed security design. A recognised security baseline, threat model, encryption, retention, logging, and incident response remain open.

## Open-point register

| Area | Open or external-validation item |
|---|---|
| Rider access | Owner bootstrap/registration, authentication, profile fields, account recovery, sessions, age-data collection and recheck; sharing/roles and cross-rider authorization are Later |
| Onboarding | Minimum dataset, import sources, manual fallback, completion flow |
| Goals | Event fields/discipline/GPX/ambition, multiple goals, goal-change effect |
| Engine | Inputs, progression/intensity/recovery rules, feasibility thresholds, output statuses |
| Rule sets | Format, versioning, validation, rollback, audit, activation, permissions, sharing |
| Workouts/Karoo | Canonical targets, distance/RPE/cadence fallbacks, official FIT/ZWO capabilities and transfer |
| Activities/Strava | Strava terms/scopes/rate limits/retention, 14-day sync behavior, retries/offline handling |
| Head unit/FIT | Reading mechanism, formats, parser rules, duplicates, manual entry |
| Matching | Eligibility details, ambiguity, one-to-one/many, unmatch/rematch |
| Completion | Thresholds, overrides, skipped/manual statuses |
| Feedback | RPE scale/load formula, clinical wording, escalation, retention |
| Adaptation | Reschedule constraints, missed-session rules, history, safety blocking |
| Security/privacy | Baseline, threat model, encryption, GDPR/retention/deletion review |

## Stubs

The deterministic-engine foundation PR adds the in-memory synthetic adapter and placeholder behaviors registered in `docs/engine/STUB_REGISTRY.md`. The rule-set `rules` object and several source-specific metadata objects are intentionally **schema-only placeholders**. Their purpose is to preserve boundaries without inventing behavior.

- **Purpose:** allow contract review before detailed rules and integrations are decided.
- **Limitations:** they impose no training, clinical, device, or provider behavior; cross-record ownership is not enforced by JSON Schema.
- **Intended replacement:** reviewed rule-set definitions, validated adapter contracts, and application-level authorization tests.

This register corresponds to US-044 / issue #44. Future executable stubs must add their location, owner, review cadence, and removal criteria.

### Saved plans, resume and version history

The single-rider local follow-up (issue #61) adds active contracts `saved-plan` **0.1.0** and
`plan-version` **0.1.0**. They store server-assigned plan/version IDs, actual timestamps, the
confirmed onboarding submission, planning request, scheduling result, rider decisions, rule-set
reference and assessment placeholders. Previous versions are retained immutably when confirmed
inputs are adjusted with a change reason. Rider-only notes are excluded from saved data, plan/history
responses, logs and hashes. Existing `planning-request` 0.4.0 and `scheduling-result` 0.2.0 are
unchanged. See `docs/engine/SAVED_PLANS.md` and `apps/web/README.md`.

### Draft generation from confirmed calendar placements

Issue #65 extends `engine-input` to `0.3.0-draft` with optional `resolved_slots` and
`planning_reference` metadata. Legacy inputs without resolved slots remain valid for legacy engine
tests; runtime saved-plan generation requires resolved slots built server-side from confirmed
calendar placements and stable session identity/template metadata. Planning-request
`structured_experience` must match the confirmed onboarding submission effective value; mismatches
are rejected. When all confirmations are resolved, the engine-gate blocked scheduling result keeps
confirmed placement context (alternatives/confirmations, still empty planned_slots and no
ready_for_engine) so the calendar and draft generation can use only confirmed placements.
Generated sessions/workouts remain draft/test-only and non-actionable; no numeric training rules or
actionability checks are changed. Migration 004 adds append-only `plan_generations` records and
`POST /api/plans/{plan_id}/generate` returns the updated plan with `latest_generation` also
included in GET plan/version responses. See `docs/engine/DRAFT_GENERATION.md`.

### Manual session status and RPE

Issue #63 introduces the separate active `session-feedback` **0.1.0** contract without changing
`saved-plan` 0.1.0 or `plan-version` 0.1.0 response shapes. It stores rider-reported manual status
(`scheduled`, `completed`, `skipped`, `missed`) and optional integer RPE 1–10 for confirmed calendar
placements only, with explicit clear-RPE semantics (omit `rpe`, never store `null`), source
version tracking and application-generated IDs/timestamps. Earlier versions stay read-only; current
versions remain mutable under optimistic revision checks. No training-load, duration × RPE,
progression, adaptation or activity-matched completion logic is added. See
`docs/engine/MANUAL_SESSION_FEEDBACK.md`.

### Packaged resources and clean-wheel evidence (PR #68)

PR #68 (`fix/clean-wheel-packaging`) merged as
`ccc88531df4c904d6739bd9ea6971d5bab8c1c9e004413e92ac89850fa9019d5` (final reviewed head
`0df7951f42414c908b9b5342d728bf5edd97b2e148498fa91f587a24010fd2e7`) packages all 18 contract schema
files and examples, rule schemas/fixtures, engine fixtures, and migrations 001-004 into the installed
`trainair_resources` package via build-time staging (`setup.py` + `MANIFEST.in`). Runtime loaders use
`importlib.resources` with a source-checkout fallback; `pytest.ini` no longer injects `pythonpath=src`
and `apps/web/local_api.py` no longer inserts `src` into `sys.path`. CI runs clean-wheel smoke checks
on Python 3.11 and 3.12 at exact head (run 52483605748, success) and on main at the merge commit (run
52484889380, success). No schema, training-rule, UI, loopback/Host/Origin, revision or actionability
behavior changed; generated drafts remain test-only and non-actionable.

### KarooMCP explicit staging boundary (US-020/US-021/US-022, issues #20/#21/#22)

Karoo export is implemented outside the engine as `src/trainair_karoo_export.py`, using the official
Python MCP Streamable HTTP client against KarooMCP main
`01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55` (verified 2026-12-29; CI run
51803722738 success). Only `hammerhead_auth_status`, `hammerhead_authorization_url` and
`hammerhead_create_workout` are supported; no update/delete/listing, reconciliation, activity import,
Strava, completion or adaptation is included. The service derives exact `synthetic_steady` power
mapping/text/identity/source hash server-side, requires explicit rider confirmation and persisted
`expected_revision`/source hash, and stages at most one reviewed draft through migration 005 export state and preserves retry attempts
through migration 006. KarooMCP has no workout list/read API, so state is last known export state,
not synchronized; exact repeats replay stored state without a second remote create; timeout/
ambiguous outcomes remain `unknown` without automatic retry; only definitively `failed` outcomes
can use the dedicated explicit retry endpoint with fresh confirmation and new attempt/receipt.
The packaged migration set now includes `006_karoo_export_retries.sql`; no new contract schema is
added and the pure engine has no Karoo dependency. Live OAuth and live Hammerhead staging/playback
acceptance remain pending; PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, and issue #21 remains open until Eyup acceptance; see
`docs/engine/KAROO_EXPORT.md` for mapping, security, configuration, tests and the separate manual
acceptance checklist.

## Out of scope for this PR

No production training rules, clinical rules, authentication provider, production/live Strava or
Karoo integration, FIT/ZWO export, automatic plan mutation, activity import/matching, training-load
calculation, progression/adaptation recommendation, missed-session stacking, rescheduling, pain/illness
workflow or production engine generation is implemented. The explicit KarooMCP staging adapter is a
separate prototype boundary for test-only generated drafts (migrations 005-006, no contract schema change;
live acceptance pending; see `KAROO_EXPORT.md`). The local single-rider SQLite adapter is prototype
persistence only, not a production database or multi-rider release. Draft generation is local
prototype/test-only output and remains non-actionable.

## Run the contract tests

From the repository root:

```sh
python -m pip install -r docs/contracts/tests/requirements.txt
python -m pytest docs/contracts/tests/test_contracts.py -q
```

The suite checks all schemas and synthetic valid/invalid fixtures, expected validation keywords and targeted negative branches, the four goal variants and 8/12-week constraint, rider ownership references plus explicit **test-only** relationship assertions, candidate versus confirmed matches and session eligibility, completion prerequisites, all proposal states, activity sources, Strava sync-request metadata, feedback variants, nested engine boundaries, timestamp validation, cross-fixture references, and the determinism requirement. Test-only relationship checks do not implement runtime authorization.

## Active application scheduling contracts

Eyup approved the PR #54 design
(https://github.com/Limbeckx/TrainAIR/pull/54#issuecomment-8126048656, merge
commit `fcf7cb9d1eea00b1dfb13567ac6576de5c39ee68cf4db4f255eee7c1758d29f1`).

- `planning-request.schema.json`: active version `0.4.0`, final `$id`
  `https://schema.trainair.local/planning-request.schema.json`, synthetic
  example `examples/planning-request.synthetic-example.json`, registry entry and
  contract tests active. Version 0.4.0 removes `time_zone` because scheduling is
  day-level only (civil dates/weekday names, no clock-time/hourly placement).
  Version 0.3.0 added required `structured_experience` (three canonical values)
  and changed `weekday_targets`: positive minutes mean the day is available and
  is the soft target; `0` means unavailable and no session may be placed on that
  day.
- `scheduling-result.schema.json`: active version `0.2.0`, final `$id`
  `https://schema.trainair.local/scheduling-result.schema.json`, synthetic
  examples `examples/scheduling-result.synthetic-example.json` and
  `examples/scheduling-result.ready-for-engine.synthetic-example.json`, registry
  entry and contract tests active. Version 0.2.0 removes `time_zone_iana` in
  alignment with planning-request 0.4.0.

### Daily availability / structured experience migration

- `planning-request` 0.3.0 → **0.4.0**: `time_zone` is removed; old 0.3.0
  requests with `time_zone` are rejected and must be reconfirmed. Scheduling is
  day-level only, with no clock-time/hourly placement.
- `scheduling-result` 0.1.0 → **0.2.0**: `time_zone_iana` is removed to match
  planning-request 0.4.0; old `0.1.0` results are rejected.
- `planning-request` 0.2.0 → **0.3.0**: old requests are rejected by the
  `contract_version` const and missing `structured_experience`; no silent
  migration is applied. A rider must reconfirm daily availability (unchecked
  days as `0`) and choose one of `New to structured training`,
  `Some structured rides`, or `Experienced with structured training`.
- `engine-input` 0.1.0-draft → **0.2.0-draft**: `recent_riding` now requires
  `structured_experience` and no longer accepts `weekly_hours`, `recent_break`,
  or `other_training`. The onboarding adapter rejects these legacy fields with
  `REMOVED_ONBOARDING_FIELDS`; fixtures and UI were migrated.
- `engine-input` 0.2.0-draft → **0.3.0-draft**: adds optional `resolved_slots`
  and `planning_reference` metadata for draft generation from confirmed calendar
  placements. Legacy inputs without resolved slots stay valid for legacy engine
  tests; runtime saved-plan generation requires resolved slots and only uses
  `ValidatedEngine` with draft/test-only, non-actionable output
  (`docs/engine/DRAFT_GENERATION.md`).
- `scheduling-result` remains `0.2.0` with clarified terminal engine-gate behavior:
  hard/duration blocked results still have empty alternatives/confirmations, while
  the engine-gate blocked result after all placements are confirmed preserves
  confirmed placement alternatives/confirmations (no planned_slots, no
  ready_for_engine) so calendar/generation can consume confirmed placements.
  Planning-request `structured_experience` must match the confirmed onboarding
  submission effective value; mismatches are rejected.
- `onboarding-submission` remains `0.1.0-draft` as an open import/corrections
  envelope; the active fixtures remove the legacy fields.
- Exact level-to-template mapping and behavior are documented in
  `docs/engine/STRUCTURED_EXPERIENCE.md` and in requirements section 8.2.

Application validation and synthetic-only scheduling mechanics live in
`src/trainair_scheduling.py`; runtime `ready_for_engine` remains unreachable
until production rules and approval gates are resolved, even though draft
resolved-slot generation now exists behind `ValidatedEngine`. The pure
engine now selects session templates using the same structured-experience
mapping as the scheduling boundary; production rules remain unresolved and
blocked.

## Engine-foundation revisions

The engine-foundation revisions proposed `x-revision: blocked-result-support` for `engine-output.schema.json`, FTP provenance fields and required `structured_experience` in `engine-input.schema.json` (that revision was `0.2.0-draft`, removing legacy `weekly_hours`/`recent_break`/`other_training`; the current schema is `0.3.0-draft`, adding optional `resolved_slots`/`planning_reference`), explicit engine metadata in session/workout contracts, and `open_points`/synthetic metadata in `engine-rule-set.schema.json`. Canonical engine zones are the seven-zone Coggan model; the proposed five-zone presentation projection is documented in `docs/engine/ZONE_PRESENTATION.md`. See `docs/engine/STRUCTURED_EXPERIENCE.md` for exact experience-level engine behavior and `docs/engine/TRACEABILITY.md` for the discrepancies and open points.

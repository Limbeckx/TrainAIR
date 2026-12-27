# Onboarding-to-engine integration adapter

## Scope and status

`src/trainair_onboarding.py` is a small application adapter that maps a
confirmed import-first onboarding submission into a schema-valid
`engine-input` envelope and invokes the public `ValidatedEngine` facade.

It is **not** a new UI feature, a plan generator, or an approval of numeric
training rules. All identifiers and values in examples and tests are synthetic.
The production draft `docs/engine/rules/raise-ftp-8w.draft.json` remains
unresolved and produces a blocked engine result. Only the explicitly named
test-only fixture `docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json`
is exercised for generated planner mechanics in synthetic tests; its values are
not training guidance.

`src/trainair_actionability.py` is a separate application-layer safeguard. It
classifies mapping diagnostics and withholds generated test-only or otherwise
non-actionable output; it does not modify the pure engine or contracted
`engine-input`/`engine-output` objects.

Related documents: `REVIEW_PR51.md` (historical review of merged PR #51), `AVAILABILITY_DECISIONS.md` (recorded decisions: AV-01/05/06/07 confirmed; AV-02/03/04/08/09/10 confirmed-with-open-detail for travel/privacy/future-engine details), `AV10_CONTRACT_MIGRATION_PROPOSAL.md` (active `planning-request` 0.3.0 and `scheduling-result` 0.1.0 contracts plus the 0.2.0 migration history), `AVAILABILITY_SCHEDULING_DESIGN.md` (application scheduling boundary, duration source, conflict/result invariants, ID/hash and date semantics), and `STRUCTURED_EXPERIENCE.md` (canonical picklist values and exact engine/scheduling behavior). Active engine input is `engine-input` 0.2.0-draft.

## Dependency direction

```text
onboarding submission (onboarding-submission.schema.json)
        |
        v
src/trainair_onboarding.py  (application adapter)
        |-- trainair_actionability: actionability safeguard/classifications
        |-- trainair_contracts: JSON Schema validators + ValidatedEngine facade
        |-- trainair_rules.load_rule_set: rule schema + canonical content hash verification
        |-- trainair_engine.deterministic_id: existing deterministic UUIDv5 convention
        |
        v
engine-input.schema.json -> ValidatedEngine -> engine-output.schema.json
```

Allowed dependency direction is **onboarding adapter -> contracts/engine public
boundary**, with the actionability safeguard outside the pure engine and
outside contracted objects. `src/trainair_engine/` imports none of
`trainair_onboarding`, `trainair_actionability`, or web code. The adapter
contains no prescription or training-rule logic.

## Public API

```python
from trainair_onboarding import (
    OnboardingMappingError,
    TestOnlyMechanicsError,
    map_confirmed_onboarding,
    run_onboarding_engine,
    run_synthetic_mechanics_proof,
)

mapping = map_confirmed_onboarding(submission, rule_set_path)
result = run_onboarding_engine(submission, rule_set_path)
tests_only = run_synthetic_mechanics_proof(submission, complete_test_only_fixture_path)
```

- `map_confirmed_onboarding(submission, rule_set_path)` validates the
  submission, loads and hash-verifies the rule file, maps the supported fields,
  validates `engine-input`, and returns an `OnboardingMapping` with:
  `engine_input`, `mapping_diagnostics`, `unmapped_fields`, and
  `preserved_submission`.
- `run_onboarding_engine(submission, rule_set_path)` performs the same mapping,
  invokes `ValidatedEngine.generate_plan(engine_input, rule_set)`, and applies
  the actionability safeguard. It returns an `ActionableOnboardingResult` with
  `actionable`, `actionability_status`, `actionability` (classifications and
  `blockers`), `mapping`, `engine_output`, and `actionable_output`. Blocked
  engine output remains available for diagnostics (and contains no plan/session/
  workout identity); generated output is exposed only when actionable.
  Test-only/synthetic generated output is withheld (`engine_output is None`,
  `actionable_output is None`).
- `run_synthetic_mechanics_proof(submission, rule_set_path)` is an explicitly
  test-only mechanics-proof API returning raw `OnboardingEngineResult`. It
  accepts only synthetic `test_only_complete` rule fixtures and requires
  synthetic/test-only output markers; it refuses production/non-test fixtures
  with `TestOnlyMechanicsError`. It is not production or actionable output.
- `OnboardingMappingError` carries explicit `.diagnostics` entries
  (`code`, `message`, `status`, `source`) and raises on invalid submissions or
  unmappable/contradictory values. Invalid submissions are never silently
  repaired.
- `trainair_rules.load_rule_set` remains the only rule-file loader. Missing,
  schema-invalid, or hash-mismatched rule files raise `RuleSetError` before
  mapping. Rule references are built from the loaded file, never from a
  hard-coded hash.

Mapping diagnostics and actionability decisions are separate from both
contracted engine objects: `engine_input` and `engine_output` have no
mapping-diagnostic or actionability properties.

## Submission validation

The adapter validates against the checked-in
`docs/contracts/onboarding-submission.schema.json` and then enforces these
actionability requirements:

| Requirement | Failure diagnostic code |
|---|---|
| JSON object and schema-valid submission | `ONBOARDING_SCHEMA_INVALID` / `SUBMISSION_NOT_OBJECT` |
| `submission_status == "confirmed"` | `SUBMISSION_NOT_CONFIRMED` |
| `confirmed_at` present and valid UTC ISO 8601 ending in `Z` | `MISSING_CONFIRMED_AT` / `INVALID_CONFIRMED_AT` |
| `rider_corrections.adult_confirmed is true` | `ADULT_CONFIRMATION_REQUIRED` |
| Submission rider matches rider-owned rule set rider and generated goal rider | `RIDER_ID_MISMATCH` |
| `imported_values` and `rider_corrections` are objects | `IMPORTED_VALUES_REQUIRED` / `RIDER_CORRECTIONS_REQUIRED` |

Adult confirmation is an onboarding eligibility gate, **not clinical clearance**.

## Effective values

Effective values are computed from a deep copy; `imported_values` and the whole
original submission are never mutated and remain available as
`preserved_submission` (including availability fields that cannot be mapped yet).

1. Start with `imported_values`.
2. Read `rider_corrections.removed_fields` as field deletions. It must be an
   array of non-empty field names, cannot name control keys, and cannot name a
   field absent from `imported_values`.
3. Apply the remaining `rider_corrections` entries as replacements/additions.
4. Treat `removed_fields` and `adult_confirmed` only as control fields; they are
   never mapped to engine metrics.
5. Reject a field that is in both `removed_fields` and the corrections instead
   of choosing one; diagnostic code is `REMOVED_FIELD_ALSO_CORRECTED`.

## Field mapping

| Onboarding effective field | `engine-input` target | Mapping and notes |
|---|---|---|
| `rider_id` | `rider_id` | Must match generated goal and rider-owned rule set. |
| `submission_id` | `onboarding_reference.submission_id` | Preserved reference to the onboarding record. |
| `goal_type` | `goal.goal_type` | Four supported contract values only; invalid values fail `engine-input` schema validation, not rewritten. |
| `duration_weeks` | `goal.duration_weeks` | Non-event goals only. Effective `duration_weeks` on an `event` goal raises `EVENT_GOAL_HAS_DURATION`; event fields on a non-event goal raise `NON_EVENT_GOAL_HAS_EVENT_FIELDS`. |
| `event_date` | `goal.event.event_date` | Event goals only. |
| `event_distance_kilometers` | `goal.event.distance_meters` | Converted with `Decimal(str(value)) * 1000`, no binary-float scaling or rounding; invalid/non-finite values fail explicitly. |
| `event_elevation_meters` | `goal.event.elevation_meters` | Event goals only; non-finite values rejected. |
| `event_ambition` | `goal.event.ambition` | Event goals only; empty ambition is omitted. |
| `rides_per_week` | `recent_riding.rides_per_week` | Direct copy; finite numeric validation. |
| `longest_ride_kilometers` | `recent_riding.longest_ride_meters` | Converted with `Decimal(str(value)) * 1000`; requires integral meters or rejects with `NON_INTEGRAL_METER_VALUE`. |
| `structured_experience` | `recent_riding.structured_experience` | Required direct copy of one of the three canonical picklist values; selects the documented engine/scheduling profile (`STRUCTURED_EXPERIENCE.md`). |
| `sensors` | `effort_capabilities.sensors` | Direct copy. |
| `indoor_setup` | `effort_capabilities.indoor_setup` | Direct copy. |
| `ftp_watts`, `ftp_source`, `ftp_method`, `ftp_date` | `fitness_metrics` same names | Grouped all-or-none. Any partial group raises `INCOMPLETE_FTP_PROVENANCE`; critical power is never substituted for FTP; non-finite FTP watts rejected. |
| `heart_rate_bpm`, `weight_kilograms`, `terrain` | `fitness_metrics` same names | Direct copy when present; non-finite numeric values rejected. |
| `display_name`, `email` | — | Profile fields; not part of `engine-input`; recorded in `unmapped_fields` and `PROFILE_FIELDS_UNMAPPED`. |
| `availability_minutes`, `long_ride_day`, `max_sessions_per_week`, `preference`, `availability_notes` | — | Not fabricated into dated `availability`; recorded in `unmapped_fields` and `AVAILABILITY_UNMAPPED`. Original submission is preserved. Daily availability is carried by the active planning-request/scheduling boundary (`weekday_targets`: positive = available target; 0 = unavailable). |
| `critical_power*` | — | Recorded as unmapped with `CRITICAL_POWER_NOT_SUBSTITUTED`; never copied to FTP. |
| Unknown fields | — | Recorded as unmapped with `UNMAPPED_ONBOARDING_FIELDS`. |
| Removed legacy fields (`weekly_hours`, `recent_break`, `other_training`) | — | Rejected with blocking `REMOVED_ONBOARDING_FIELDS`; must be removed/reconfirmed, never silently mapped. |
| `removed_fields`, `adult_confirmed` | — | Control fields only; never engine metrics. |

`fitness_metrics` with partial FTP provenance is rejected before `engine-input`
validation. Input and output objects are always validated against the actual
`engine-input.schema.json` and `engine-output.schema.json` contracts.

## Deterministic identifiers and timestamps

The repository's existing UUIDv5 namespace/formula is exposed through
`trainair_engine.deterministic_id(kind, *parts)` and reused by the adapter:

- `goal_id = deterministic_id("goal", rider_id, submission_id)`
- `engine_input_id = deterministic_id("engine_input", rider_id, submission_id, rule_set_id, rule_set_content_hash)`

No random UUID or wall-clock value is used. `goal.created_at` uses
`submission.confirmed_at`. This is a **working assumption** for goal creation
time pending a separate goal-creation decision; it is documented here rather
than adding a clock dependency to the engine.

`rule_set_reference` is built from the loaded, schema- and hash-verified rule
file: `rule_set_id`, `version`, and `content_hash` come from `load_rule_set`.
The production draft and complete test fixture have different loaded hashes;
the adapter hard-codes neither.

## Diagnostics

Fatal diagnostics raise `OnboardingMappingError`:

| Code | Meaning |
|---|---|
| `ONBOARDING_SCHEMA_INVALID`, `SUBMISSION_NOT_OBJECT` | Submission is not a schema-valid onboarding object. |
| `SUBMISSION_NOT_CONFIRMED`, `MISSING_CONFIRMED_AT`, `INVALID_CONFIRMED_AT` | Submission is not an actionable confirmed record with a valid timestamp. |
| `ADULT_CONFIRMATION_REQUIRED` | Explicit 18+ confirmation is missing or false. |
| `RIDER_ID_MISMATCH` | Submission, generated goal, or rider-owned rule set rider mismatches. |
| `IMPORTED_VALUES_REQUIRED`, `RIDER_CORRECTIONS_REQUIRED`, `INVALID_REMOVED_FIELDS`, `REMOVED_CONTROL_FIELD`, `REMOVED_FIELD_NOT_IMPORTED`, `REMOVED_FIELD_ALSO_CORRECTED` | Invalid effective-value correction structure or contradiction. |
| `MISSING_GOAL_TYPE`, `EVENT_GOAL_HAS_DURATION`, `NON_EVENT_GOAL_HAS_EVENT_FIELDS` | Goal mapping would be ambiguous or would silently rewrite the submission. |
| `INVALID_MAPPED_NUMBER`, `NON_INTEGRAL_METER_VALUE` | A numeric value is non-finite, or a conversion cannot be performed exactly without coercion/rounding. |
| `INCOMPLETE_FTP_PROVENANCE` | FTP watts/source/method/date group is incomplete. |
| `ENGINE_INPUT_SCHEMA_INVALID` | Mapped object fails `engine-input.schema.json`. |

Non-fatal mapping diagnostics are returned in `mapping_diagnostics` and are
sorted deterministically:

| Code | Status | Meaning |
|---|---|---|
| `PROFILE_FIELDS_UNMAPPED` | `working-assumption` | `display_name`/`email` cannot enter `engine-input`. |
| `AVAILABILITY_UNMAPPED` | `open` | Weekly availability/scheduling fields omitted because the approved weekly-to-dated mapping is not implemented yet; recorded product decisions and narrower open details are in `AVAILABILITY_DECISIONS.md`. |
| `SAFETY_SCREENING_OPEN` | `open` | Adult confirmation is not clinical clearance; no approved screening mapping exists, so `safety_restrictions` is omitted. |
| `CRITICAL_POWER_NOT_SUBSTITUTED` | `proposed` | Critical-power data was not mapped or substituted for FTP. |
| `UNMAPPED_ONBOARDING_FIELDS` | `open` | Other unsupported effective fields were preserved in the original submission only. |

## Actionability safeguard

`src/trainair_actionability.py` is an application-layer guard outside the pure
engine and outside contracted `engine-input`/`engine-output` objects.
`run_onboarding_engine` calls `assess_actionability` after the engine and:

- returns `ActionableOnboardingResult` with `actionable`,
  `actionability_status`, `actionability.blockers`,
  `actionability.diagnostic_classifications`, `mapping`, `engine_output`, and
  `actionable_output`;
- withholds generated output (`engine_output is None`, `actionable_output is
  None`) when any blocker remains or the engine output is synthetic/test-only;
- exposes blocked engine output for diagnostics because it has no plan/session/
  workout identity;
- keeps `actionable_output` available only when `actionable` is true.

### Mapping diagnostic classifications

Every mapping diagnostic is classified in
`trainair_actionability.MAPPING_DIAGNOSTIC_POLICY`.

**Blocking fatal mapping diagnostics (`classification: blocking`,
`blocks_actionable: true`):** rationale: mapping stops with
`OnboardingMappingError`, so no actionable engine input or output can be
produced. Codes: `ONBOARDING_SCHEMA_INVALID`, `SUBMISSION_NOT_OBJECT`,
`SUBMISSION_NOT_CONFIRMED`, `MISSING_CONFIRMED_AT`, `INVALID_CONFIRMED_AT`,
`ADULT_CONFIRMATION_REQUIRED`, `RIDER_ID_MISMATCH`,
`IMPORTED_VALUES_REQUIRED`, `RIDER_CORRECTIONS_REQUIRED`,
`INVALID_REMOVED_FIELDS`, `REMOVED_CONTROL_FIELD`,
`REMOVED_FIELD_NOT_IMPORTED`, `REMOVED_FIELD_ALSO_CORRECTED`,
`MISSING_GOAL_TYPE`, `EVENT_GOAL_HAS_DURATION`,
`NON_EVENT_GOAL_HAS_EVENT_FIELDS`, `INVALID_MAPPED_NUMBER`,
`NON_INTEGRAL_METER_VALUE`, `INCOMPLETE_FTP_PROVENANCE`,
`REMOVED_ONBOARDING_FIELDS`, `ENGINE_INPUT_SCHEMA_INVALID`.

| Non-fatal mapping diagnostic | Status | Classification | Blocks actionable | Rationale |
|---|---|---|---|---|
| `PROFILE_FIELDS_UNMAPPED` | `working-assumption` | `non-blocking` | No | `display_name`/`email` are profile fields intentionally excluded from `engine-input`; they do not change planning semantics. |
| `AVAILABILITY_UNMAPPED` | `open` | `requires_product_decision` | Yes | Weekly-to-dated engine availability mapping is not implemented. Daily availability is enforced by the active `planning-request` 0.3.0 scheduling boundary; exact behavior and structured-experience profiles are in `STRUCTURED_EXPERIENCE.md`. Active contracts: `planning-request` 0.3.0, `engine-input` 0.2.0-draft, `scheduling-result` 0.1.0; production engine scheduling remains unimplemented. |
| `SAFETY_SCREENING_OPEN` | `open` | `requires_product_decision` | Yes | Adult confirmation is eligibility only, not clinical clearance; screening wording/outcomes require qualified review and a product decision. |
| `UNMAPPED_ONBOARDING_FIELDS` | `open` | `blocking` | Yes | Unknown/unsupported effective fields cannot be silently ignored for actionable planning; each must be mapped or explicitly resolved. |
| `CRITICAL_POWER_NOT_SUBSTITUTED` | `proposed` | `blocking` | Yes | Critical power is not FTP; actionable planning requires resolved FTP semantics rather than an alternate metric. |

Unclassified mapping diagnostics fail closed as `blocking` with a documented
rationale. Mapping diagnostics for omitted fields include a `fields` array;
each unmapped field must be explicitly listed in matching field metadata
(`PROFILE_FIELDS_UNMAPPED` only `display_name`/`email`, `AVAILABILITY_UNMAPPED`
only the five availability/scheduling fields,
`CRITICAL_POWER_NOT_SUBSTITUTED` only `critical_power*`, and
`UNMAPPED_ONBOARDING_FIELDS` only its listed unknown fields). One diagnostic
cannot account for an unrelated unmapped field; unaccounted fields produce a
`blocking` `UNCLASSIFIED_UNMAPPED_FIELDS` blocker.

Engine handling is fail-closed:

- Every engine diagnostic blocks actionable use unless explicitly classified
  non-blocking with documented rationale. All current engine diagnostic codes
  in `ENGINE_DIAGNOSTIC_POLICY` are `blocking`; unknown diagnostic codes and
  missing/unknown diagnostic statuses (including `external-validation` and
  `working-assumption` statuses) block. `TEST_ONLY_OUTPUT` is `blocking` for
  synthetic/test-only generated output.
- Every non-generated engine result blocks (`ENGINE_OUTPUT_NOT_GENERATED`).
- Feasibility must be present with an explicitly approved state; no feasibility
  state is currently approved, so `open`, `working-assumption`, known-but-
  unapproved, missing, and unknown feasibility states all block
  (`FEASIBILITY_UNRESOLVED`, `FEASIBILITY_STATE_NOT_APPROVED`,
  `FEASIBILITY_STATE_MISSING`, `FEASIBILITY_STATE_UNKNOWN`).
- Any assessment with `external_validation: true` or an external-validation
  status blocks (`ASSESSMENT_REQUIRES_EXTERNAL_VALIDATION`); missing/unknown
  external-validation markers block (`ASSESSMENT_EXTERNAL_VALIDATION_UNKNOWN`).
- Rule-validation and production-activation states must be explicitly present,
  known, and approved. No approved production validation/activation state
  exists in current contracts, so missing/unknown/not-approved states block
  (`RULE_VALIDATION_STATE_*` / `PRODUCTION_ACTIVATION_STATE_*`).
  `synthetic=false`, `test_only=false`, or absent markers never imply approval;
  until explicit production activation approval exists, no generated output is
  actionable.
- Unknown diagnostic codes/statuses and malformed diagnostic/assessment/
  feasibility structures fail closed.

### Test-only mechanics proof quarantine

`run_synthetic_mechanics_proof` is the only raw mechanics-proof API. It is
explicitly named test-only, requires a synthetic `test_only_complete` rule file
and engine output marked `synthetic: true` and `test_only: true`, and raises
`TestOnlyMechanicsError` otherwise. It is used only in explicitly named
synthetic/test-only tests for deterministic mechanics and fresh-process proof;
it is never production or actionable output. The complete fixture is not
modified or activated.

## Availability and safety status

- **Availability:** `engine-input.availability` currently expects dated
  `{date, duration_minutes}` entries; the current engine ignores it and uses
  fixed `synthetic_plan` dates (see `AVAILABILITY_SCHEDULING_DESIGN.md`).
  Onboarding collects weekday minutes, long-ride day, max sessions, preference,
  and notes. Product decisions are recorded in `AVAILABILITY_DECISIONS.md`:
  **AV-01, AV-05, AV-06, and AV-07 confirmed**; **AV-02, AV-03, AV-04, AV-08,
  AV-09, and AV-10 confirmed-with-open-detail**. Recorded choices include a
  rider-confirmed plan start date (not derived from onboarding `confirmed_at`),
  detected-but-rider-confirmed IANA timezone, separate hard constraints and soft
  preferences, rider review for both hard and soft conflicts, and explicit rider
  confirmation for any session outside soft available-minute targets (soft must
  not become silent overbooking). AV-05 defines “too short” as availability
  window shorter than planned session duration; no separate numeric training
  minimum is introduced. AV-07 confirms start and week-8 FTP assessment
  placeholders count toward `max_sessions_per_week` (protocols remain
  external-validation placeholders). AV-10 approved defaults now set active
  request version `0.3.0` (superseding 0.2.0 for the daily-availability and
  structured-experience follow-up), inclusive blocked ranges with single-day
  `start_date == end_date`, rejection of `start_date > end_date`, and all seven
  weekday keys required with positive minutes = available soft target and `0` =
  unavailable/no placement. Active application contracts are `planning-request`
  0.3.0, `engine-input` 0.2.0-draft, and `scheduling-result` 0.1.0, with
  synthetic-only scheduling mechanics in `src/trainair_scheduling.py` and
  documented structured-experience template profiles in
  `STRUCTURED_EXPERIENCE.md`; `ready_for_engine` is gated/unreachable in
  runtime. Remaining narrow open details are future resolved-slot
  engine-input/production-duration approval, notes privacy/retention, and
  timezone travel/history. No weekly-to-dated production engine mapping is
  implemented. The adapter omits the field, reports `AVAILABILITY_UNMAPPED`,
  preserves the entire original submission, and the safeguard blocks actionable
  output; it does not invent dates, add unapproved properties, or weaken the
  schema.
- **Safety:** `adult_confirmed` is an eligibility confirmation, not clinical
  clearance. No screening questions, outcomes, restrictions, or clinical
  wording are invented. `safety_restrictions` is omitted with
  `SAFETY_SCREENING_OPEN`, and the safeguard blocks actionable output. If
  execution later needs that field, it must use only an explicitly reviewed
  pending behavior and remain labelled proposed/open; no such behavior is
  activated here.
- **Engine support:** The engine prototype accepts only the 8-week `raise_ftp`
  slice. Other supported onboarding goals/durations map without field rewriting
  and receive the engine's unsupported/open diagnostics and a blocked result.

## Synthetic fixtures

- `docs/engine/fixtures/onboarding-submission.confirmed.synthetic.json`:
  confirmed synthetic 8-week `raise_ftp` onboarding submission with synthetic
  profile, availability, FTP provenance, and heart-rate/weight values.
- `docs/engine/rules/raise-ftp-8w.draft.json`: production-like unresolved draft;
  adapter integration must block with unresolved-rule diagnostics.
- `docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json`:
  explicitly synthetic/test-only planner-mechanics fixture; generated output is
  proven only in named test-only tests and is not training guidance.

No real rider or health data is used.

## Verification commands and observed results

All commands below were run from the repository root unless noted; the local
Python interpreter used for this review was the cached Python 3.14 test
environment with `PYTHONPATH` cleared:

```sh
env -u PYTHONPATH /home/hermes/.hermes/cache/scratch/trainair-engine-venv/bin/python -m pytest tests/trainair_engine -q
# 186 passed in 3.28s

env -u PYTHONPATH /home/hermes/.hermes/cache/scratch/trainair-engine-venv/bin/python -m pytest docs/contracts/tests/test_contracts.py -q
# 59 passed in 0.34s

cd apps/web
npm test
# Test Files  2 passed (2)
# Tests       16 passed (16)

npm run build
# vite v7.3.8 production build succeeded (1.19s)
```

The engine suite includes the adapter integration tests in
`tests/trainair_engine/test_onboarding_adapter.py` (23 tests) and the
application actionability tests in
`tests/trainair_engine/test_onboarding_actionability.py` (22 tests), covering:

- imported/corrected/removed values and removal-correction conflicts;
- cleared FTP group and incomplete provenance rejection;
- unconfirmed, missing/invalid timestamp, missing/failed adult confirmation,
  and rider mismatch failures;
- critical-power non-substitution and non-finite numeric rejection;
- event/non-event duration and kilometer-to-meter conversion;
- availability diagnostics and preserved original submission;
- deterministic IDs, repeated output, and fresh-process equality;
- schema validation of input/output and mapping-diagnostic separation;
- blocked production draft and synthetic/test-only complete fixture behavior;
- rule-loader hash verification and import-boundary checks;
- actionability classifications/blockers, open availability/safety/unknown
  diagnostics blocking actionable output, test-only generated output withheld,
  and production draft remaining blocked;
- fail-closed handling of every engine diagnostic, external-validation and
  working-assumption/unknown statuses, unresolved/missing/unknown feasibility,
  external-validation assessments, missing/unknown/unapproved production
  rule-validation and activation states, and partially accounted unmapped
  fields;
- explicit synthetic/test-only mechanics proof quarantine and refusal of
  non-test fixtures.

CI runs the same two Python suites on Python 3.11/3.12 and the web test/build
jobs. No production numeric progression, recovery, interval-dose,
session-duration, long-ride, FTP-testing, or assessment rules were added or
changed.

## Adapter open points

- Weekly-to-dated availability mapping is not implemented. Recorded decisions
  are in `AVAILABILITY_DECISIONS.md`: **AV-01, AV-05, AV-06, and AV-07
  confirmed**; **AV-02, AV-03, AV-04, AV-08, AV-09, and AV-10
  confirmed-with-open-detail**, with narrower open details still listed there.
  Recorded semantics include rider-confirmed plan start date,
  detected-but-rider-confirmed IANA timezone, separate hard constraints and soft
  preferences, rider review for hard and soft conflicts, explicit rider
  confirmation for sessions outside soft available-minute targets, and
  too-short window conflicts without silent session resizing/moving. Active
  application contracts (PR #54 design approved, `fcf7cb9`) and synthetic-only
  mechanics are in `AV10_CONTRACT_MIGRATION_PROPOSAL.md` and
  `AVAILABILITY_SCHEDULING_DESIGN.md`; production engine scheduling and runtime
  `ready_for_engine` remain unimplemented/gated.
- Reviewed safety screening behavior and wording; no clinical decision is made
  by this adapter, and `SAFETY_SCREENING_OPEN` blocks actionable output.
- Broader engine support for `event`, `get_fit`, `ride_farther`, and 12-week
  plans; today they are preserved and blocked with explicit engine diagnostics.
- Goal-creation timestamp semantics (currently documented working assumption:
  `confirmed_at`).
- Identifier/canonicalization governance and rule-set activation approval remain
  the existing repository working assumptions/open decisions.

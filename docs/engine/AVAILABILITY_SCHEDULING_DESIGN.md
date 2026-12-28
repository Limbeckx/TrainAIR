# Availability scheduling design

**Status:** **design approved by Eyup**
(https://github.com/Limbeckx/TrainAIR/pull/54#issuecomment-8126048656, merge
commit `fcf7cb9d1eea00b1dfb13567ac6576de5c39ee68cf4db4f255eee7c1758d29f1`).
Application contract validation and synthetic-only scheduling mechanics are
implemented in `src/trainair_scheduling.py`. Production engine
generation/scheduling is not integrated; runtime `ready_for_engine` is
intentionally unreachable until a separate resolved-slot engine-input contract
and production planned-session-duration approval exist. The follow-up daily availability / structured experience work updates
`planning-request` to 0.4.0 (removing time_zone; day-level scheduling only)
and `scheduling-result` to 0.2.0 (removing time_zone_iana), and both the engine
and scheduling boundary select documented structured-experience profiles.
Production numeric training rules remain unchanged and blocked.

Related documents/files:

- Decisions: `docs/engine/AVAILABILITY_DECISIONS.md`
- Contract/migration record: `docs/engine/AV10_CONTRACT_MIGRATION_PROPOSAL.md`
- Active planning request: `docs/contracts/planning-request.schema.json` (`0.4.0`)
- Active engine input: `docs/contracts/engine-input.schema.json` (`0.2.0-draft`)
- Structured-experience mapping: `docs/engine/STRUCTURED_EXPERIENCE.md`
- Active conflict/result contract:
  `docs/contracts/scheduling-result.schema.json` (`0.2.0`)
- Application boundary: `src/trainair_scheduling.py`

## 1. Current behavior and the gap

The current engine **ignores `engine-input.availability`** and generates
sessions from fixed `synthetic_plan` dates:

- `docs/contracts/engine-input.schema.json:73-94` models `availability` as dated
  `{date, duration_minutes}` entries, and its `x-open-points` still describe
  availability semantics as open.
- `src/trainair_engine/engine.py:113-178` (`_generated`) sorts
  `rule_set["rules"]["prototype"]["synthetic_plan"]` by week/date/family/variant.
  It sets `scheduled_date` from `spec["date"]` (`engine.py:134`),
  `duration_minutes` from `spec["duration_minutes"]` (`engine.py:136`), and
  workout step duration as `spec["duration_minutes"] * 60` (`engine.py:157`).
  It never reads `engine_input.get("availability")` or any weekly targets,
  blocked dates, long-ride day, session cap, or structured experience.
- The production-like draft `docs/engine/rules/raise-ftp-8w.draft.json` has
  `activation: blocked` and unresolved required numeric rules, including
  `session_duration_minutes` (`status: open`). It has no `synthetic_plan`, so
  `generate_plan` returns a blocked result with no plan/sessions/workouts.
- Only the explicitly synthetic/test-only fixture
  `docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json` has a
  fixed `synthetic_plan` (2027-01-04, 2027-01-06, 2027-01-08, 2027-01-10, each
  45 minutes; see fixture lines 182-224) and its `session_duration_minutes` is
  `status: test-only`, `value: 45`. Its values are not training guidance and it
  is quarantined to named test-only mechanics proof.
- `src/trainair_onboarding.py` omits weekly onboarding availability from
  `engine-input`, emits `AVAILABILITY_UNMAPPED`, and preserves the original
  submission. `src/trainair_actionability.py` blocks actionable output while
  `AVAILABILITY_UNMAPPED` remains unresolved. This behavior stays unchanged.

Therefore production scheduling is not integrated: fixed fixture dates are test
mechanics only, not availability-respecting production scheduling, and the
production draft is blocked before generation. The current engine cannot consume
an approved schedule and must not be treated as doing so. The active application
boundary currently implements input/result validation, deterministic
synthetic-only candidate mechanics, and fail-closed gates only.

## 2. Recommendation: scheduling belongs in the application boundary

**Recommendation:** calendar scheduling belongs in a dedicated **application
scheduling boundary**, not in the pure engine and not as post-processing of
engine output.

The application boundary owns the stateful and rider-facing planning workflow:

- validating and reconfirming the active versioned planning request (`0.4.0`),
  including explicit `plan_start_date`, all seven weekday keys with `0` meaning
  unavailable/no placement (positive minutes = available soft target), inclusive
  blocked ranges, hard long-ride/session-cap/equipment constraints, soft
  preferences, structured experience, and reconfirmation of existing submissions
  without silent migration;
- day-level civil-date/weekday interpretation (no clock time, hourly slots or
  IANA timezone);
- producing conflict/rider-confirmation results, collecting explicit rider
  decisions, and asking the rider to adjust hard conflicts or confirm soft
  conflict/outside-target cases without silent ranking;
- preserving raw rider-only notes outside engine/actionable input and scheduling
  hashes, and keeping existing submissions preserved until explicitly
  reconfirmed;
- producing an immutable, approved schedule/slot input for a separate later
  engine-generation step through an explicitly approved contract boundary.

The pure engine remains the I/O-free deterministic core. It must not import
onboarding, web, actionability, persistence, or rider-UI
logic. After an approved contract/engine change, the pure engine should
materialize sessions/workouts from approved rules and an **immutable resolved
schedule/slot input**; it should not infer dates from weekly availability,
`confirmed_at`, or fixed fixture dates, and it must not mutate a schedule after
materialization. That engine/contract change is **not implemented**.

Why not put scheduling in the pure engine?

- Availability scheduling includes rider interaction and explicit confirmation
  of soft conflicts/outside-target sessions; those are application workflow
  state, not stateless core rules.
- Timezone confirmation, travel/history policy, reconfirmation of preserved
  onboarding submissions, notes privacy, and persistence are application
  concerns outside the engine's contract boundary.
- The current `synthetic_plan` is test scaffolding with fixed dates and
  durations; treating it as scheduling would leak test-only behavior into
  production semantics.

Why not post-process generated output or mutate approved plans?

- The engine output is a generated plan with session/workout identities and
  hashes. Moving dates, changing duration, deleting an over-cap session, or
  patching conflicts after generation would silently modify generated output
  and break deterministic provenance.
- Scheduling must resolve hard constraints and rider confirmations **before**
  final engine generation. If a rider later changes constraints/confirmations,
  create a new versioned request/decision and reconfirm; preserve the prior
  approved plan. Any adaptation uses the existing pending
  `plan-change-proposal` boundary with explicit rider confirmation, never a
  silent mutation.

### Boundary flow (application implementation)

Scope implemented: input/result validation, deterministic synthetic-only
candidate mechanics, and fail-closed gates.

1. Validate the active `planning-request` 0.4.0 contract plus application
   validation (civil dates, `start_date <= end_date`, finite
   values) and explicit preserved-source/rider-decision inputs; reject
   unresolved/invalid cases fail-closed.
2. Obtain approved planned session intents and durations from an approved
   production source (section 3). If any required planned duration is
   unavailable/unapproved, fail closed.
3. Build candidate day-level civil-date slots using the explicit
   `plan_start_date`; apply hard constraints and return competing
   soft-placement alternatives for explicit rider choice without silent ranking.
4. Emit the active versioned scheduling-result contract. Do not silently rank,
   shrink, lengthen, move, or drop sessions. Hard conflicts block and ask the
   rider to adjust; soft conflicts and outside-target sessions ask for explicit
   rider confirmation; overlapping outside-target and too-short-window
   conditions are combined into one conflict with one rider action rather than
   contradictory actions.
5. Only when no blocking/unresolved conflicts remain, produce an immutable
   approved schedule/slot input with deterministic identity/hash. Runtime
   `ready_for_engine` is currently gated behind a blocking
   `resolved_slot_engine_contract_unavailable` conflict until a separate
   resolved-slot engine-input contract is approved. No post-generation edits are
   permitted.
6. Preserve the original onboarding submission and old plan versions; changing a
   confirmed request requires reconfirmation/new version, not silent migration
   or mutation.

## 3. Source of planned session durations and fail-closed rule

**Source:** a planned session's duration must come from an **approved production
session-duration/prescription source in the approved rule set for the plan**
(with rule-set ID/version/content hash and explicit provenance). It is a
property of the prescribed session/session family or approved per-session
prescription—not of the rider's availability window.

It must **not** come from:

- `soft_preferences.weekday_targets` or the selected availability window;
- `plan_start_date`/calendar math;
- recent ride history or UI defaults;
- a test-only fixture's `synthetic_plan[].duration_minutes` or
  `session_duration_minutes.value: 45` in production;
- an invented numeric training minimum or an LLM/application guess.

**Current state and fail-closed behavior:**

- Production draft `raise-ftp-8w.draft.json` has
  `session_duration_minutes.status: open` and `activation: blocked`. There is
  **no approved production planned-session duration** today.
- Scheduling/plan generation must fail closed when duration is unavailable,
  unresolved, `open`, `external-validation`-only, non-positive/non-finite, or
  lacks an approved production source: return a blocked/confirmation result with
  the active `planned_session_duration_unavailable` conflict
  (`blocks_scheduling: true`, `rider_action: resolve_blocking_condition`) and
  produce **no scheduled slots, sessions, workouts, plan ID, or actionable
  output**. Do not fall back to weekday target minutes, availability window
  length, `confirmed_at`, fixed fixture dates/durations, or a newly invented
  minimum. Structured duration provenance on candidate slots includes rule-set
  ID/version/content hash, approval status, duration rule key, and rule status;
  free-text provenance is rejected by schema.
- Test-only complete fixtures may exercise mechanics only inside explicitly
  named synthetic/test-only tests through
  `run_synthetic_scheduling_mechanics`; their 45-minute values remain
  quarantined and are never production durations. The general runtime
  `schedule_planning_request` fails closed on test-only/unapproved durations.

**AV-05 semantics:** a **too-short availability window** means the window is
shorter than the planned session duration (from the approved source above).
This produces a **conflict for rider review**; never silently shorten,
lengthen, or move the session. There is no separate numeric training minimum;
if the availability window cannot hold the planned duration, surface the
conflict and rider decision rather than fitting the session to the window.

**AV-07 semantics:** start and week-8 FTP assessment placeholders count toward
`max_sessions_per_week`; their protocols remain external-validation
placeholders. This design does not invent assessment protocols, doses, or
durations; if an assessment placeholder cannot be represented in a future
approved scheduler without an approved protocol/duration source, it remains an
external-validation placeholder and the scheduler fails closed rather than
inventing values. Exceeding the cap (including those placeholders) is a hard
conflict; do not silently drop or move the long ride or exceed the cap.

## 4. Versioned conflict/rider-confirmation result boundary

The active boundary is `docs/contracts/scheduling-result.schema.json`
(`result_version: "0.2.0"`, final `$id`
`https://schema.trainair.local/scheduling-result.schema.json`). It is an
**application scheduling boundary result, not engine output** and never contains
or modifies generated engine sessions/workouts/plan IDs/approved plans.

Implemented result invariants:

- **Hard conflicts, unavailable duration, unavailable assessment placeholder
  representation, and the engine-contract gate all set
  `blocks_scheduling: true`** with `rider_action` matching the conflict kind.
- **Blocked results have empty `planned_slots` and empty
  `placement_alternatives`**.
- **Pending, declined, or unresolved soft/outside-target confirmations prevent
  `ready_for_engine`**; the application returns `confirmation_required` with
  non-empty alternatives, conflicts, and confirmation state.
- **Competing soft-placement alternatives are returned per session** without a
  rank/score field or silent selection; the rider selects explicitly via a
  timestamped confirmation record. Deterministic sorted order is not a
  preference ranking.
- **`ready_for_engine` requires** approved confirmed durations and approved rule
  set, no blocking conflicts, all confirmations confirmed with explicit rider
  confirmation and timestamp, valid cross-references, non-empty approved
  planned slots, and non-synthetic/non-test-only markers. Runtime never returns
  it: after all mechanics are resolved, the application returns `blocked` with
  `resolved_slot_engine_contract_unavailable`.
- **Cross-reference and status consistency** are checked both by schema
  conditionals and by the application (`validate_scheduling_result`):
  unique IDs, confirmation/conflict references, selected-alternative ownership,
  blocked/confirmation/ready status shape, provenance matching the rule-set
  reference, and canonical input hash matching when inputs are supplied.
- **Soft/outside-target/too-short semantics:** hard constraints are never
  silently relaxed; soft conflicts ask the rider without silent ranking; every
  session outside its weekday target requires explicit rider confirmation;
  unavailable/unapproved durations block with no slots/sessions/workouts/plan;
  raw notes are excluded from request/result/hashes; existing submissions remain
  preserved and require explicit reconfirmation.
- **Overlap handling:** when a planned session exceeds a positive weekday target
  (availability window shorter than planned duration), the application emits a
  single combined `outside_weekday_target_and_too_short_window` conflict with
  `rider_action: explicit_confirmation` and the outside-target confirmation
  required—never a second contradictory action. A zero weekday target means
  unavailable and receives no placement (so no outside-target conflict is
  created for that day); no session is silently resized/moved.
- A result contains candidate/resolved immutable slot shapes, not engine
  `plan_id`/`sessions`/`workouts`; only a future approved engine-generation
  contract may produce those. No post-generation mutation.

Synthetic examples:
`docs/contracts/examples/scheduling-result.synthetic-example.json` and the
schema-only ready example
`docs/contracts/examples/scheduling-result.ready-for-engine.synthetic-example.json`
(never produced by runtime).

## 5. Deterministic ID and hash implications

Existing conventions to preserve (`src/trainair_engine/canonical.py`):

- Canonical JSON is UTF-8, sorted keys, compact separators, no NaN/Infinity;
  `canonical_hash` is SHA-256 over canonical JSON and excludes only top-level
  `content_hash` (nested references remain content).
- `deterministic_id(kind, *parts)` uses UUIDv5 with the fixed repository
  namespace and canonical hash input. No random IDs, wall clock, or current
  timestamp in pure engine/adapters.
- Current engine IDs derive from input and rule content:
  `engine_output_id = deterministic_id("output", engine_input, rule_set)`,
  `plan_id = deterministic_id("plan", engine_input, rule_set["content_hash"])`,
  session IDs from `plan_id` + sorted index, workout IDs from session ID; output
  `input_hash = canonical_hash(engine_input)` (`engine.py:80-81, 115-127`).

Implications implemented by the application scheduling boundary
(`src/trainair_scheduling.py`):

- `input_hash` is canonical SHA-256 over the explicit planning request,
  preserved source submission with raw notes stripped recursively,
  rule-set reference, and normalized explicit rider decisions. No random IDs or
  wall-clock reads are used. `result_id`, conflict/confirmation IDs, alternative
  IDs, and slot IDs are deterministic UUIDv5 values derived from canonical
  inputs/decisions/rule content; changing confirmed input, rule content, or
  decisions changes the relevant IDs/hashes. Current `request_id` remains an
  explicit input; future ID derivation details remain tied to the future
  engine-input contract.
- Changing any confirmed field—start date, blocked
  dates, weekday targets, long-ride day, cap, equipment capability, preferred
  environment, source submission/reconfirmation, or rule-set content—changes
  the canonical input/result identity. Produce a new versioned
  request/result/plan; preserve the old record; do not silently edit an approved
  plan or reuse its IDs.
- Raw notes are excluded from canonical scheduling inputs/hashes; only explicit
  structured fields and rider confirmation/reconfirmation records are hashed.
- If a future approved engine-input/contract change adds resolved scheduling
  slots or references, its canonical representation changes the engine
  `input_hash` and derived plan/session/workout IDs. This is a migration impact,
  not a reason to mutate existing plans; no active `engine-input` change is made
  in this implementation.
- Assessment placeholders counted toward the cap are represented
  deterministically from the approved rule source; no timestamp/randomness may
  decide placement. Exact placeholder representation remains external-validation
  and open-detail work.

## 6. Date semantics (day-level only)

- `plan_start_date` is an explicit rider-confirmed ISO `YYYY-MM-DD` civil date;
  it is never derived from onboarding `confirmed_at` or a UTC date stamp.
- Scheduling is day-level only: no clock times, hourly slots or IANA timezone
  are required or stored. `planning-request` 0.4.0 removes `time_zone` and
  `scheduling-result` 0.2.0 removes `time_zone_iana`; requests carrying
  `time_zone` are rejected and must be reconfirmed.
- Weekday names and dates are civil dates (`YYYY-MM-DD`) used as calendar days,
  not UTC-shifted timestamps. Timestamps (`confirmed_at`) remain UTC ISO values
  ending `Z`.
- Blocked dates/ranges are all-day and **inclusive**; single-day blocks use
  `start_date == end_date`; application validation rejects
  `start_date > end_date`. Recurring commitments and timed blocks are deferred.
- `weekday_targets` requires all seven keys `mon`–`sun`; positive minutes mean the day is available and is the soft target; `0` (an unchecked UI day) means unavailable and the scheduler places no session on that day. Entered UI hours convert to minutes and reach the scheduler; checked days require a positive whole-minute value.
- **Structured experience:** `structured_experience` is a required planning-request 0.4.0 field with three canonical values. The scheduling boundary selects the same documented session-template profile as the pure engine (New = 3 week-1 templates, Some = 4, Experienced = 5 in the test-only complete fixture); see `STRUCTURED_EXPERIENCE.md`. Daily availability, caps, blocked dates, long-ride day, equipment and rider confirmations remain authoritative; an unavailable long-ride day yields `LONG_RIDE_DAY_UNAVAILABLE`, and all days unavailable yields `NO_AVAILABLE_DAYS`.
- No timed blocks, recurring commitments, weather automation, or travel
  automation are implemented.

## 7. Synthetic test matrix (implemented tests)

All examples use synthetic IDs/data only. No production numeric rules or
fixtures are activated. Implemented coverage is in
`tests/trainair_engine/test_scheduling.py` and active contract tests.

| Area | Synthetic test | Expected design behavior |
|---|---|---|
| Current-state evidence | Inspect/repeat engine mechanics with complete test-only fixture | Engine uses fixed `synthetic_plan` dates/durations; ignores availability; output remains test-only/quarantined and never actionable. |
| Availability ignored today | Feed differing weekly availability into current engine input / mapping | `AVAILABILITY_UNMAPPED` remains; current engine does not schedule from availability; safeguard blocks actionable output. |
| Explicit start date | Reconfirm planning request with explicit `plan_start_date`; omit it | Required explicit date accepted only when present; `confirmed_at` never substitutes; missing date rejected. |
| Legacy timezone removed | Include `time_zone` in a 0.4.0 request or `time_zone_iana` in a 0.2.0 result | Rejected; scheduling is day-level only with no clock-time/hourly placement. |
| Weekday keys | Omit one of `mon`..`sun`; set one to `0` | Omitted key rejected; `0` valid and means unavailable/no placement (receives no session); positive minutes are soft targets, never hard upper bounds. |
| Inclusive blocked range | Range `2027-02-15..2027-02-19`; single-day `2027-03-02..2027-03-02`; reversed range | Inclusive endpoints blocked; single-day valid; reversed range rejected by application validation. |
| Hard long ride/cap/equipment | Move long ride silently; exceed cap; set `indoor_setup: false` with indoor session | Hard conflict blocks and asks rider adjust; no silent move/cap overflow/indoor prescription. |
| Assessment placeholders | Start and week-8 placeholders plus training sessions at cap | Placeholders count toward `max_sessions_per_week`; exceeding cap hard conflict; protocols remain external-validation placeholders. |
| Soft targets/outside target | Session exceeds weekday target minutes | Explicit rider confirmation required; no silent overbooking; soft conflict asks rider without silent ranking. |
| Too-short window | Availability window shorter than planned session duration | Conflict for rider review; no silent shorten/lengthen/move; no separate numeric minimum. |
| Duration source fail-closed | Unresolved production `session_duration_minutes` / missing duration source | Block with active `planned_session_duration_unavailable` conflict (`blocks_scheduling: true`); empty slots/alternatives/no sessions/workouts/plan; never use target/fixture duration in production. |
| Hard/soft conflict result | Build synthetic scheduling result with hard and soft conflicts, then confirmations | Hard blocks and asks adjustment; soft/explicit confirmations ask rider; no silent ranking; result boundary contains no engine sessions/workouts. |
| Notes exclusion | Add raw notes to request/result/canonical input | Rejected/excluded; notes stay rider-only and absent from hashes/engine/actionable output. |
| No post-processing/mutation | Try to change generated session date/duration to fit availability; change confirmed plan | Forbidden: no post-generation date/duration patching; changes create new request/result/plan version requiring reconfirmation; old plan preserved. |
| Determinism/hashes | Repeat same confirmed input/rule content; then change a confirmed constraint and reconfirm | Same canonical IDs/hashes/result; changed input yields new IDs/hash/version; prior plan preserved; no random IDs/wall clock. |
| Preserved blocked behavior | Existing suites plus active application scheduling tests | `AVAILABILITY_UNMAPPED` and every existing actionability block unchanged; production draft blocked; only test-only mechanics proof runs in quarantined tests. |
| Result invariants | Schema/application validation tests | Hard/duration conflicts block with empty planned_slots/alternatives; when all confirmations are resolved, the engine-gate blocked result retains confirmed placement context (alternatives/confirmations, still empty planned_slots and no ready_for_engine) so draft generation can use only confirmed placements; pending/declined confirmations prevent ready; ready requires approved durations/timestamps/cross-references; runtime always gates ready behind the engine-contract conflict. Planning-request structured_experience must match the confirmed onboarding submission effective value. |
| Notes/identity determinism | Mutate preserved notes, confirmed inputs, rule content, decisions; repeat across fresh processes | Notes excluded from result/hash; changed input/rule/decisions change IDs/hashes; fresh-process outputs equal; no wall clock/random IDs. |

## 8. Explicit non-goals

- No production engine generation integration, resolved-slot `engine-input`
  contract, weekly-to-dated production scheduler, or runtime-reachable
  `ready_for_engine`; the active application contracts and synthetic-only
  mechanics do not generate sessions/workouts/plan IDs or actionable output.
- No changes to production numeric training rules, rule activation, fixtures,
  pure engine, onboarding adapter, or actionability blocking behavior; no real
  rider data.
- No post-processing of generated engine output; no silent mutation of approved
  plans; no plan version overwrites.
- No invented planned-session duration, numeric training minimum, assessment
  protocol, FTP-testing instruction, or clinical/safety wording.
- No recurrence, timed blocks, weather automation, travel/history automation,
  notes retention/encryption/support/deletion implementation, UI redesign,
  database/auth, or issue closure.
- No claim that remaining open AV-02/AV-03/AV-04/AV-08/AV-09/AV-10 details
  (travel/history, notes privacy, future engine-contract/production-duration
  approval) are decided; only the PR #54 approved design and explicitly scoped
  application contracts/synthetic mechanics are implemented.

# Availability scheduling design

**Status:** **design-review proposal only — not approved, not implemented.**
This document defines a proposed boundary for weekly-to-dated availability
scheduling and the versioned conflict/rider-confirmation result boundary. It
does not implement scheduling, register a contract, change active
`engine-input`/`engine-output`/rule schemas, activate fixtures or actionable
output, change production numeric training rules, or use real rider data.

Related documents/files:

- Decisions: `docs/engine/AVAILABILITY_DECISIONS.md`
- Contract/migration proposal: `docs/engine/AV10_CONTRACT_MIGRATION_PROPOSAL.md`
- Final-candidate planning request (unregistered):
  `docs/contracts/proposals/planning-request.schema.json` (`0.2.0`)
- Proposed conflict/result boundary (unregistered):
  `docs/contracts/proposals/scheduling-result.schema.json`
  (`0.1.0-proposed`, exact details under AV-10 review)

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
  blocked dates, long-ride day, session cap, or timezone.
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
  `AVAILABILITY_UNMAPPED` remains unresolved. This behavior stays unchanged in
  this design PR.

Therefore there is no approved scheduling implementation today: fixed fixture
dates are test mechanics only, not availability-respecting scheduling, and the
production draft is blocked before generation. The current engine cannot consume
an approved schedule and must not be treated as doing so.

## 2. Recommendation: scheduling belongs in the application boundary

**Recommendation:** calendar scheduling belongs in a dedicated **application
scheduling boundary**, not in the pure engine and not as post-processing of
engine output.

The application boundary owns the stateful and rider-facing planning workflow:

- validating and reconfirming the versioned planning request (`0.2.0`
  final-candidate), including explicit `plan_start_date`, confirmed IANA
  timezone, all seven weekday keys with `0` meaning no target, inclusive
  blocked ranges, hard long-ride/session-cap/equipment constraints, soft
  preferences, and reconfirmation of existing submissions without silent
  migration;
- civil-date/weekday interpretation in the confirmed IANA timezone;
- producing conflict/rider-confirmation results, collecting explicit rider
  decisions, and asking the rider to adjust hard conflicts or confirm soft
  conflict/outside-target cases without silent ranking;
- preserving raw rider-only notes outside engine/actionable input and scheduling
  hashes, and keeping existing submissions preserved until explicitly
  reconfirmed;
- producing an immutable, approved schedule/slot input for a separate later
  engine-generation step through an explicitly approved contract boundary.

The pure engine remains the I/O-free deterministic core. It must not import
onboarding, web, actionability, timezone-detection, persistence, or rider-UI
logic. After an approved contract/engine change, the pure engine should
materialize sessions/workouts from approved rules and an **immutable resolved
schedule/slot input**; it should not infer dates from weekly availability,
`confirmed_at`, or fixed fixture dates, and it must not mutate a schedule after
materialization. That engine/contract change is **not implemented in this PR**.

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

### Boundary flow (proposed, not implemented)

1. Validate the confirmed/reconfirmed `planning-request` 0.2.0 candidate
   (unregistered until approval); reject unresolved exact-field/open-result
   cases fail-closed.
2. Obtain approved planned session intents and durations from an approved
   production source (section 3). If any required planned duration is
   unavailable/unapproved, fail closed.
3. Build candidate local-date slots in the confirmed IANA timezone using the
   explicit `plan_start_date`; apply hard constraints and soft preferences.
4. Emit a versioned conflict/rider-confirmation result (section 4). Do not
   silently rank, shrink, lengthen, move, or drop sessions. Hard conflicts block
   and ask the rider to adjust; soft conflicts and outside-target sessions ask
   for explicit rider confirmation; too-short windows conflict for rider review.
5. Only when no blocking/unresolved conflicts remain, produce an immutable
   approved schedule/slot input with deterministic identity/hash. The pure
   engine may then generate canonical sessions/workouts from approved rules and
   that immutable schedule via a future approved contract. No post-generation
   date/duration edits are permitted.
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
  an explicit proposed diagnostic code such as
  `PLANNED_SESSION_DURATION_UNAVAILABLE` (final code/result fields remain open),
  and produce **no scheduled sessions, workouts, plan ID, or actionable
  output**. Do not fall back to weekday target minutes, availability window
  length, `confirmed_at`, fixed fixture dates/durations, or a newly invented
  minimum.
- Test-only complete fixtures may exercise mechanics only inside explicitly
  named synthetic/test-only tests; their 45-minute values remain quarantined and
  are never production durations.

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

The proposed boundary is unregistered at
`docs/contracts/proposals/scheduling-result.schema.json` (proposed
`result_version: 0.1.0-proposed`; exact fields, final version, schema ID, and
conflict-result details remain **open** under AV-10 confirmed-with-open-detail).
It is an **application scheduling boundary result, not engine output** and must
never contain or modify generated engine sessions/workouts/approved plans.

Required semantics for every result:

- **Hard conflicts block scheduling** and ask the rider to adjust. Hard
  constraints include `long_ride_day`, `max_sessions_per_week` (with start and
  week-8 FTP assessment placeholders counted), all-day inclusive `blocked_dates`,
  and equipment capability (`indoor_setup: false` prohibits indoor sessions).
  Hard constraints are never silently relaxed.
- **Soft conflicts ask the rider** with no silent ranking; the result remains
  blocked from `ready_for_engine` until explicitly confirmed/resolved.
- **Every session outside its weekday target requires explicit rider
  confirmation**, even though weekday targets are soft (no silent overbooking).
- **Too-short window conflicts** require rider review and never silently
  shorten/lengthen/move a session; no numeric training minimum is introduced.
- **Unavailable/unapproved planned session duration** blocks with no scheduled
  slots/sessions; outcome cannot be `ready_for_engine`.
- **Raw notes remain excluded**: no `availability_notes` in request/result/
  engine input/hashes; retention/encryption/support/deletion remain open before
  real rider data.
- **Existing submissions remain preserved** and require explicit
  reconfirmation; no silent migration. No result can bypass
  `AVAILABILITY_UNMAPPED`/actionability blocks until implementation is approved.
- A result may list candidate/resolved immutable slots and confirmation records,
  but it produces no engine `plan_id`, `sessions`, or `workouts`; only a future
  approved engine-generation contract may do that. No post-generation mutation.

Illustrative synthetic example:
`docs/contracts/proposals/scheduling-result.synthetic-example.json` (synthetic
values only; not production durations or training guidance).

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

Implications for the proposed scheduling boundary:

- Planning/scheduling identities and hashes must be derived from explicit
  canonical confirmed input plus approved rule-set/duration source and explicit
  rider decisions; `confirmed_at` is an input timestamp, never read from a
  clock inside rules. Exact ID derivation/names remain AV-10 exact-field open
  details (`request_id`/`result_id`/slot IDs are proposed, not implemented).
- Changing any confirmed field—start date, confirmed IANA timezone, blocked
  dates, weekday targets, long-ride day, cap, equipment capability, preferred
  environment, source submission/reconfirmation, or rule-set content—changes
  the canonical input/result/plan identity. Produce a new versioned
  request/result/plan; preserve the old record; do not silently edit an approved
  plan or reuse its IDs.
- Raw notes are excluded from canonical scheduling inputs/hashes; only explicit
  structured fields and rider confirmation/reconfirmation records are hashed.
- If a future approved engine-input/contract change adds resolved scheduling
  slots or references, its canonical representation changes the engine
  `input_hash` and derived plan/session/workout IDs. This is a migration impact,
  not a reason to mutate existing plans; no active `engine-input` change is made
  in this design PR.
- Assessment placeholders counted toward the cap are represented
  deterministically from the approved rule source; no timestamp/randomness may
  decide placement. Exact placeholder representation remains external-validation
  and open-detail work.

## 6. Timezone and date semantics

- `plan_start_date` is an explicit rider-confirmed ISO `YYYY-MM-DD` civil date
  in the rider-confirmed IANA timezone; never derived from onboarding
  `confirmed_at` or a UTC date stamp.
- The app may detect timezone only as a suggestion; the rider must confirm the
  IANA identifier (`time_zone.rider_confirmed: true`). Application validation
  must reject unknown/missing IANA zones fail-closed; exact validation mechanism
  is open.
- Weekday names and local dates are evaluated in the confirmed IANA timezone.
  Dates are civil dates (`YYYY-MM-DD`), not UTC-shifted timestamps; DST does not
  silently move an all-day blocked date. Timestamps (`confirmed_at`) are UTC ISO
  values ending `Z`.
- Blocked dates/ranges are all-day and **inclusive**; single-day blocks use
  `start_date == end_date`; application validation rejects
  `start_date > end_date`. Recurring commitments and timed blocks are deferred.
- `weekday_targets` requires all seven keys `mon`–`sun`; `0` means no target.
- **Open:** timezone changes/travel and historical-plan timezone behavior. Do not
  silently re-zone an existing plan; a future timezone change requires explicit
  decision/reconfirmation and new version under approved semantics.
- No timed blocks, recurring commitments, weather automation, or travel
  automation are implemented.

## 7. Synthetic test matrix (proposed; not implemented here)

All examples must use synthetic IDs/data only. No production numeric rules or
fixtures are activated.

| Area | Synthetic test | Expected design behavior |
|---|---|---|
| Current-state evidence | Inspect/repeat engine mechanics with complete test-only fixture | Engine uses fixed `synthetic_plan` dates/durations; ignores availability; output remains test-only/quarantined and never actionable. |
| Availability ignored today | Feed differing weekly availability into current engine input / mapping | `AVAILABILITY_UNMAPPED` remains; current engine does not schedule from availability; safeguard blocks actionable output. |
| Explicit start date | Reconfirm planning request with explicit `plan_start_date`; omit it | Required explicit date accepted only when present; `confirmed_at` never substitutes; missing date rejected. |
| Confirmed IANA timezone | Detected suggestion without `rider_confirmed`; unknown IANA zone | Rejected fail-closed; confirmed valid IANA zone stored with plan. |
| Weekday keys | Omit one of `mon`..`sun`; set one to `0` | Omitted key rejected; `0` valid and means no target; soft targets never hard upper bounds. |
| Inclusive blocked range | Range `2027-02-15..2027-02-19`; single-day `2027-03-02..2027-03-02`; reversed range | Inclusive endpoints blocked; single-day valid; reversed range rejected by application validation. |
| Hard long ride/cap/equipment | Move long ride silently; exceed cap; set `indoor_setup: false` with indoor session | Hard conflict blocks and asks rider adjust; no silent move/cap overflow/indoor prescription. |
| Assessment placeholders | Start and week-8 placeholders plus training sessions at cap | Placeholders count toward `max_sessions_per_week`; exceeding cap hard conflict; protocols remain external-validation placeholders. |
| Soft targets/outside target | Session exceeds weekday target minutes | Explicit rider confirmation required; no silent overbooking; soft conflict asks rider without silent ranking. |
| Too-short window | Availability window shorter than planned session duration | Conflict for rider review; no silent shorten/lengthen/move; no separate numeric minimum. |
| Duration source fail-closed | Unresolved production `session_duration_minutes` / missing duration source | Block with proposed duration-unavailable diagnostic; empty slots/no sessions/workouts/plan; never use target/fixture duration in production. |
| Hard/soft conflict result | Build synthetic scheduling result with hard and soft conflicts, then confirmations | Hard blocks and asks adjustment; soft/explicit confirmations ask rider; no silent ranking; result boundary contains no engine sessions/workouts. |
| Notes exclusion | Add raw notes to request/result/canonical input | Rejected/excluded; notes stay rider-only and absent from hashes/engine/actionable output. |
| No post-processing/mutation | Try to change generated session date/duration to fit availability; change confirmed plan | Forbidden: no post-generation date/duration patching; changes create new request/result/plan version requiring reconfirmation; old plan preserved. |
| Determinism/hashes | Repeat same confirmed input/rule content; then change a confirmed constraint and reconfirm | Same canonical IDs/hashes/result; changed input yields new IDs/hash/version; prior plan preserved; no random IDs/wall clock. |
| Preserved blocked behavior | Existing suites plus proposed unregistered files | `AVAILABILITY_UNMAPPED` and every existing actionability block unchanged; production draft blocked; only test-only mechanics proof runs in quarantined tests. |

## 8. Explicit non-goals

- No weekly-to-dated scheduling implementation, scheduler code, runtime
  behavior change, or active contract registration.
- No changes to production numeric training rules, rule activation, fixtures,
  engine/adapter/actionability blocking behavior, or real rider data.
- No post-processing of generated engine output; no silent mutation of approved
  plans; no plan version overwrites.
- No invented planned-session duration, numeric training minimum, assessment
  protocol, FTP-testing instruction, or clinical/safety wording.
- No recurrence, timed blocks, weather automation, travel/history automation,
  notes retention/encryption/support/deletion implementation, UI redesign,
  database/auth, or issue closure.
- No decision-closure or implementation claim for open AV-10 exact field/
  schema-ID/conflict-result details; those remain for Eyup's design approval.

# AV-10 contract and migration record

**Status:** **design approved by Eyup**
(https://github.com/Limbeckx/TrainAIR/pull/54#issuecomment-8126048656, merge
commit `fcf7cb9d1eea00b1dfb13567ac6576de5c39ee68cf4db4f255eee7c1758d29f1`).
The approved application contracts are active: `planning-request` **0.3.0** and
`scheduling-result` **0.1.0**, both with final schema IDs, registry entries,
synthetic examples, and contract tests. Application validation and
synthetic-only scheduling mechanics are implemented outside the pure engine.
Production engine generation/scheduling is not integrated; runtime
`ready_for_engine` remains unreachable until a separate resolved-slot
engine-input contract and production planned-session-duration approval exist.
AV-05 and AV-07 are confirmed; AV-10 remains **confirmed-with-open-detail** for
remaining travel/history, notes privacy, and future engine-contract details.

Related documents/files:

- Decision record: `docs/engine/AVAILABILITY_DECISIONS.md`
- Scheduling design (application boundary, durations, conflicts, ID/hash and
  date semantics): `docs/engine/AVAILABILITY_SCHEDULING_DESIGN.md`
- Active planning-request schema:
  `docs/contracts/planning-request.schema.json` (`0.3.0`)
- Active engine input: `docs/contracts/engine-input.schema.json` (`0.2.0-draft`)
- Structured-experience mapping: `docs/engine/STRUCTURED_EXPERIENCE.md`
- Synthetic example:
  `docs/contracts/examples/planning-request.synthetic-example.json`
- Active scheduling-result schema:
  `docs/contracts/scheduling-result.schema.json` (`0.1.0`)
- Application boundary: `src/trainair_scheduling.py`

## Approved defaults recorded in this proposal

- AV-05 **confirmed:** “too short” means the availability window is shorter than
  the **planned session duration**. Produce a conflict for rider review. Never
  silently shorten, lengthen, or move the session. No separate numeric training
  minimum is introduced.
- AV-07 **confirmed:** Start and week-8 FTP assessment placeholders count toward
  `max_sessions_per_week`. Their protocols remain **external-validation
  placeholders**.
- AV-10 approved defaults: request version **`0.3.0`**;
  blocked-date `end_date` is **inclusive**; single-day blocks use
  `start_date == end_date`; application validation rejects
  `start_date > end_date`; all seven weekday keys are required, with positive
  minutes meaning an available soft target and `0` meaning unavailable/no placement; required `structured_experience`.
- AV-10 stays **confirmed-with-open-detail** for travel/history, notes privacy,
  and future resolved-slot engine-input/production-duration details.

## Why a separate application/request contract

The confirmed availability decisions introduce product semantics that cannot be
represented safely by adding fields to `engine-input.schema.json` or by
changing the existing onboarding submission without migration:

- an explicit rider-confirmed `plan_start_date` (not derived from
  `confirmed_at`);
- a rider-confirmed IANA timezone stored with the plan;
- explicit separation of hard constraints and soft preferences;
- inclusive all-day blocked date ranges with single-day equality;
- hard long-ride day, hard maximum sessions per week (including start/week-8
  assessment placeholders), and hard indoor-equipment capability;
- soft weekday targets (all seven keys present; positive = available target;
  `0` = unavailable/no placement), required structured experience, and
  indoor/outdoor preference;
- no raw availability notes in engine/actionable input or scheduling hashes;
- explicit reconfirmation for existing onboarding submissions rather than silent
  migration.

The active contract is a versioned **application/request** boundary:
`planning-request.schema.json`. The application scheduling boundary—not
post-processing of generated engine output—is implemented in
`src/trainair_scheduling.py` and described in `AVAILABILITY_SCHEDULING_DESIGN.md`.
Existing onboarding availability fields remain unmapped for production engine
generation, the onboarding adapter emits `AVAILABILITY_UNMAPPED`, and the
actionability safeguard continues to block actionable output.

## Active contract versions and registration

- Active planning-request schema:
  `docs/contracts/planning-request.schema.json`.
- `x-contract-version`: **`0.3.0`**; required `contract_version`: const
  **`"0.3.0"`**.
- Final `$id`:
  `https://schema.trainair.local/planning-request.schema.json`.
- Active scheduling-result schema:
  `docs/contracts/scheduling-result.schema.json`; `x-contract-version` **`0.1.0`**,
  `result_version` const **`"0.1.0"`**, final `$id`
  `https://schema.trainair.local/scheduling-result.schema.json`.
- Both are registered in `trainair_contracts.CONTRACTS`,
  `docs/contracts/tests/test_contracts.py`, and the active 15-contract scope
  with synthetic examples and tests. `engine-input` was revised to
  `0.2.0-draft` for required structured experience and removal of legacy fields.
- Runtime scheduling validates both active contracts and application invariants,
  returns deterministic synthetic-only mechanics through
  `run_synthetic_scheduling_mechanics`, and always gates `ready_for_engine`
  behind a blocking `resolved_slot_engine_contract_unavailable` condition.

**Remaining open details:** timezone travel/history, notes privacy/retention,
future resolved-slot engine-input contract, and production planned-session-
duration approval. No production numeric training rule is activated.

## Active fields (0.3.0)

| Field | Type / constraint (active 0.3.0) | Decision source and notes |
|---|---|---|
| `contract_version` | const `"0.3.0"` | AV-10: active request version 0.3.0. |
| `request_id` | UUID pattern | Synthetic/proposed identifier convention; deterministic derivation documented in scheduling design. |
| `rider_id` | UUID pattern | Ownership working assumption. |
| `source_submission_id` | UUID pattern | Traceability to the onboarding submission being reconfirmed. |
| `confirmed_at` | UTC ISO timestamp ending `Z` | Explicit reconfirmation timestamp for this request; not a plan start date. |
| `confirmed_by_rider` | const `true` | Explicit reconfirmation/migration gate; no silent migration. |
| `plan_start_date` | ISO date | AV-01: rider explicitly chooses/confirms; `confirmed_at` is never used as start date. |
| `time_zone.iana_id` | non-empty string | AV-02: confirmed IANA timezone; application validates against IANA database. Travel/history remain open. |
| `time_zone.rider_confirmed` | const `true` | AV-02: app may detect, rider must confirm. |
| `structured_experience` | enum: `New to structured training`, `Some structured rides`, `Experienced with structured training` | Required from the follow-up picklist; selects the documented engine/scheduling session-template profile (`STRUCTURED_EXPERIENCE.md`). Never bypasses availability, cap, blocked dates or rider confirmation. |
| `hard_constraints.blocked_dates` | array of `{start_date, end_date}` all-day dates | AV-04/AV-10: inclusive ranges; single-day uses `start_date == end_date`; application rejects `start_date > end_date`; recurring/timed blocks deferred. |
| `hard_constraints.long_ride_day` | enum `mon`..`sun` | AV-07: hard; long ride cannot be moved silently. |
| `hard_constraints.max_sessions_per_week` | integer `1..7` | AV-07: hard cap; start and week-8 FTP assessment placeholders count toward it; protocols remain external-validation placeholders. Active constraint range mirrors the prototype. |
| `hard_constraints.equipment_capabilities.indoor_setup` | boolean | AV-08: hard capability; if false, indoor sessions cannot be prescribed. |
| `soft_preferences.weekday_targets` | object with required `mon`..`sun` integers >= 0 | AV-03/AV-10: all seven keys required, `0` means unavailable/no placement (positive minutes = available soft target); soft targets, not hard upper bounds; any session outside targets requires explicit rider confirmation; no silent overbooking. |
| `soft_preferences.indoor_outdoor_preference` | enum `indoor`, `outdoor`, `no_preference` | AV-08: soft preference; weather automation deferred. |
| Availability notes | **absent** | AV-09: raw notes are rider-only and never sent to engine/actionable output or scheduling hashes; retention/encryption/support/deletion open before real rider data. |
| Numeric minimum duration | **absent** | AV-05: too-short = availability window shorter than planned session duration; conflict for rider review; no separate numeric training minimum; never silently shorten/lengthen/move. |
| Assessment-count flag | **absent** | AV-07: counting is confirmed scheduling semantics (start/week-8 placeholders count toward `max_sessions_per_week`); protocols remain external-validation placeholders. |

The entire request is `additionalProperties: false`; unknown/extra fields
(including raw notes) are rejected rather than silently dropped. Conflict
handling (AV-06), explicit outside-target confirmation, hard constraints, and
duration fail-closed behavior are application scheduling semantics implemented
in `src/trainair_scheduling.py` and documented in
`AVAILABILITY_SCHEDULING_DESIGN.md`; JSON Schema alone cannot enforce them.

## Migration policy

1. **No silent migration.** Existing confirmed `onboarding-submission` records
   (active contract version `0.1.0-draft`) do not satisfy the new planned
   request fields and must not be rewritten/defaulted into `planning-request`
   records. They remain preserved as-is.
2. **Rider reconfirmation required.** To produce a planning request from an
   existing submission, the application must show and collect/confirm:
   explicit `plan_start_date` (never derived from onboarding `confirmed_at`);
   detected-or-selected IANA timezone with explicit rider confirmation; soft
   weekday targets (all seven keys, positive = available target, `0` =
   unavailable/no placement); inclusive all-day blocked
   dates/ranges; hard long-ride day, hard maximum sessions, hard indoor
   capability; soft indoor/outdoor preference; and the notes/privacy notice.
   The resulting request gets its own `request_id`, `source_submission_id`, new
   `confirmed_at`, and `confirmed_by_rider: true`.
3. **Existing onboarding records remain blocked.** Until reconfirmed under an
   approved contract and scheduling design, existing records continue to produce
   `AVAILABILITY_UNMAPPED` and cannot produce actionable output; there is no
   fallback to dates inferred from `confirmed_at` or UTC weekday guesses.
4. **Notes stay rider-only.** Raw `availability_notes` are not copied into the
   planning request, engine input, scheduling hashes, or actionable output.
   Storage retention, encryption, support access, and deletion require a
   separate privacy decision before collecting real rider data.
5. **Production engine scheduling remains unimplemented.** The approved design
   now has active application contracts and synthetic-only scheduling mechanics.
   Production engine generation, a resolved-slot engine-input contract, and
   production planned-session-duration approval remain a separate future task.
   Scheduling must not post-process generated output or mutate approved plans;
   production numeric training rules remain unchanged.

## Migration test matrix (implemented contract/application tests)

| Test | Synthetic setup | Asserted behavior |
|---|---|---|
| Existing submission alone rejected by new request schema | Current synthetic confirmed onboarding submission without new fields | Fails `planning-request` 0.3.0 (missing `contract_version`, reconfirmation fields, `plan_start_date`, `time_zone`, hard/soft objects). Existing submission stays preserved and blocked. |
| Valid reconfirmed request | `planning-request.synthetic-example.json` (version 0.3.0) | Passes active 0.3.0 schema; preserved submission is explicit and unchanged. |
| Version mismatch | Missing version, old `0.2.0-proposed`, `0.2.0`, or any version other than `0.3.0` | Rejected; active version is const `0.3.0`; no silent migration. Missing `structured_experience` is also rejected. |
| Explicit start date required | Omit `plan_start_date`; try setting `confirmed_at` to a valid timestamp | Rejected; `confirmed_at` never substitutes for `plan_start_date` (AV-01). |
| Timezone confirmation required | Omit `rider_confirmed` or set false | Rejected; detected timezone alone is not sufficient (AV-02). |
| Unknown/malformed IANA zone | `iana_id` non-empty but not in IANA database (application check) | Application rejects before scheduling; schema alone checks non-empty string; travel/history semantics remain open. |
| All seven weekday keys required | Omit one of `mon`..`sun` | Rejected by schema; all seven keys required; `0` means unavailable/no placement (positive minutes = available soft target) (AV-03/AV-10). |
| Weekday target zero | All seven keys present, one target `0` | Valid; `0` means unavailable/no placement (positive minutes = available soft target); soft scheduling semantics still require explicit confirmation for any outside-target session. |
| Notes never accepted | Add `availability_notes`/raw notes to request | Rejected by `additionalProperties: false`; notes stay rider-only and excluded from hashes (AV-09). |
| Inclusive blocked range | `blocked_dates: [{start_date: "2027-02-15", end_date: "2027-02-19"}]` | Valid; both endpoints and intervening dates are blocked (inclusive). |
| Single-day blocked date | `start_date == end_date` | Valid; one all-day blocked date. |
| Invalid blocked range | `start_date > end_date` | Application validation rejects before scheduling; JSON Schema date format alone cannot enforce ordering. |
| Hard capability false | `indoor_setup: false` | Schema valid; scheduler must not prescribe indoor sessions (application behavior test). |
| Soft targets outside confirmation | A scheduled session duration exceeds weekday target minutes | Session is outside stated available minutes; explicit rider confirmation required; no silent overbooking. |
| Too-short window | Availability window shorter than planned session duration | Conflict for rider review; never silently shorten/lengthen/move; no separate numeric training minimum (AV-05). |
| Assessment placeholders count toward cap | Plan includes start and week-8 FTP assessment placeholders plus sessions up to cap | Both placeholders count toward `max_sessions_per_week`; exceeding cap is a hard conflict; protocols remain external-validation placeholders (AV-07). |
| Hard conflict | Blocked date/long-ride/cap/equipment conflict, or unavailable duration | Scheduling blocks and asks rider to adjust; no silent relaxation; conflict result versioned boundary required (AV-06). |
| Soft conflict | Competing soft preferences | Rider asked; no silent ranking (AV-06). |
| Planned session duration unavailable | Draft rule set has unresolved `session_duration_minutes` or no approved duration source | Fail closed with `planned_session_duration_unavailable` conflict (`blocks_scheduling: true`); no slots/sessions/workouts/plan; never use weekday target or synthetic fixture duration in production. |
| Deterministic reconfirmation/version | Same confirmed request and rule content repeated; then change confirmed start/constraint and reconfirm | Same IDs/hashes/result; changed canonical input yields new request/schedule/result IDs; prior approved plan is preserved and never mutated. |
| Synthetic-only scheduling mechanics | Complete test-only fixture through named `run_synthetic_scheduling_mechanics` | Explicit `synthetic: true`/`test_only: true`; competing alternatives and confirmations implemented; runtime `ready_for_engine` remains unreachable; no engine sessions/workouts/plan IDs. |
| Active behavior unchanged | Existing engine/contract/web tests | Existing suites remain green; pure engine/onboarding/actionability blocks unchanged; production draft blocked; no fixture/rule activation; no production weekly-to-dated engine mapping. |

## Approved implementation status

1. Design approval recorded; active contracts registered in the contracts
   registry, examples, and contract tests with final schema IDs.
2. Application validation, reconfirmation/source matching, deterministic
   synthetic-only scheduling mechanics, and result invariants implemented in
   `src/trainair_scheduling.py`.
3. Production engine generation, a resolved-slot engine-input contract, and
   production planned-session-duration approval remain out of scope and open.

## Validation (observed)

Validation results for the active contracts, application scheduling tests, and
all existing suites are recorded in the pull-request description after running
both Python suites, web tests/build, schema/example validation, and
`git diff --check`. Pure engine, `engine-input`/`engine-output`,
onboarding adapter, and actionability blocking behavior were not changed.

## Open decisions carried forward

- Timezone changes, travel, and historical-plan behavior.
- Notes retention, encryption, support access, and deletion before real rider
  data.
- Future resolved-slot engine-input contract and production approved
  planned-session-duration values/rule-set activation (production draft remains
  unresolved/blocked; not approved by this implementation).

# AV-10 contract and migration proposal

**Status:** **design-review proposal — final-candidate schema version `0.2.0`,
unregistered, non-active, not implemented, pending design approval.** AV-10
remains **confirmed-with-open-detail** for remaining exact field, schema-ID, and
conflict-result details. This document records approved defaults and produces
the final-candidate planning-request schema/example diff and migration test
matrix. It does not register the active contract, implement weekly-to-dated
scheduling, change `engine-input`, change the onboarding adapter/actionability
behavior, activate production rules, or activate fixtures.

Related documents/files:

- Decision record: `docs/engine/AVAILABILITY_DECISIONS.md`
- Scheduling design (application boundary, durations, conflicts, ID/hash and
  date semantics): `docs/engine/AVAILABILITY_SCHEDULING_DESIGN.md`
- Unregistered final-candidate schema:
  `docs/contracts/proposals/planning-request.schema.json` (`0.2.0`)
- Synthetic example:
  `docs/contracts/proposals/planning-request.synthetic-example.json`
- Unregistered conflict/result boundary proposal:
  `docs/contracts/proposals/scheduling-result.schema.json`

## Approved defaults recorded in this proposal

- AV-05 **confirmed:** “too short” means the availability window is shorter than
  the **planned session duration**. Produce a conflict for rider review. Never
  silently shorten, lengthen, or move the session. No separate numeric training
  minimum is introduced.
- AV-07 **confirmed:** Start and week-8 FTP assessment placeholders count toward
  `max_sessions_per_week`. Their protocols remain **external-validation
  placeholders**.
- AV-10 approved defaults: final-candidate request version **`0.2.0`**;
  blocked-date `end_date` is **inclusive**; single-day blocks use
  `start_date == end_date`; application validation rejects
  `start_date > end_date`; all seven weekday keys are required, with `0` meaning
  no target.
- AV-10 stays **confirmed-with-open-detail** for remaining exact field,
  schema-ID, and conflict-result details. Timezone travel/history and notes
  privacy remain open.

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
- soft weekday targets (all seven keys present; `0` = no target) and
  indoor/outdoor preference;
- no raw availability notes in engine/actionable input or scheduling hashes;
- explicit reconfirmation for existing onboarding submissions rather than silent
  migration.

The proposed contract is a new versioned **application/request** boundary:
`planning-request.schema.json`. The application scheduling boundary—not
post-processing of generated engine output—is described in
`AVAILABILITY_SCHEDULING_DESIGN.md`. Until approval and a separately approved
implementation, existing onboarding availability fields remain unmapped, the
adapter emits `AVAILABILITY_UNMAPPED`, and the actionability safeguard blocks
actionable output.

## Final-candidate contract version and registration

- Proposed schema path:
  `docs/contracts/proposals/planning-request.schema.json` (not under the active
  contract list).
- Final-candidate `x-contract-version`: **`0.2.0`**.
- Required top-level `contract_version`: const **`"0.2.0"`**.
- Proposed `$id`: `https://schema.trainair.local/proposals/planning-request.schema.json`
  (proposal namespace; final schema ID remains open under AV-10).
- The schema is deliberately **not** added to `trainair_contracts.CONTRACTS`,
  `docs/contracts/tests/test_contracts.py`, or the web/engine runtime until
  design approval and registration. The existing 13 active contracts and their
  tests are unchanged.
- The proposed conflict/rider-confirmation result boundary is also unregistered:
  `docs/contracts/proposals/scheduling-result.schema.json`; its exact
  fields/version/schema ID remain open conflict-result details.

**Remaining AV-10 open details:** exact field names, final schema ID, and
conflict-result/rider-confirmation details. Timezone travel/history and notes
privacy remain open outside AV-10. Migration-test implementation/approval is
still pending design approval.

## Final-candidate fields (diff summary)

| Field | Type / constraint (0.2.0 candidate) | Decision source and notes |
|---|---|---|
| `contract_version` | const `"0.2.0"` | AV-10 approved default: final-candidate version 0.2.0. |
| `request_id` | UUID pattern | Synthetic/proposed identifier convention; deterministic derivation documented in scheduling design. |
| `rider_id` | UUID pattern | Ownership working assumption. |
| `source_submission_id` | UUID pattern | Traceability to the onboarding submission being reconfirmed. |
| `confirmed_at` | UTC ISO timestamp ending `Z` | Explicit reconfirmation timestamp for this request; not a plan start date. |
| `confirmed_by_rider` | const `true` | Explicit reconfirmation/migration gate; no silent migration. |
| `plan_start_date` | ISO date | AV-01: rider explicitly chooses/confirms; `confirmed_at` is never used as start date. |
| `time_zone.iana_id` | non-empty string | AV-02: confirmed IANA timezone; application validates against IANA database. Travel/history remain open. |
| `time_zone.rider_confirmed` | const `true` | AV-02: app may detect, rider must confirm. |
| `hard_constraints.blocked_dates` | array of `{start_date, end_date}` all-day dates | AV-04/AV-10: inclusive ranges; single-day uses `start_date == end_date`; application rejects `start_date > end_date`; recurring/timed blocks deferred. |
| `hard_constraints.long_ride_day` | enum `mon`..`sun` | AV-07: hard; long ride cannot be moved silently. |
| `hard_constraints.max_sessions_per_week` | integer `1..7` | AV-07: hard cap; start and week-8 FTP assessment placeholders count toward it; protocols remain external-validation placeholders. Candidate bound `7` mirrors prototype; exact constraint details are part of AV-10 field review. |
| `hard_constraints.equipment_capabilities.indoor_setup` | boolean | AV-08: hard capability; if false, indoor sessions cannot be prescribed. |
| `soft_preferences.weekday_targets` | object with required `mon`..`sun` integers >= 0 | AV-03/AV-10: all seven keys required, `0` means no target; soft targets, not hard upper bounds; any session outside targets requires explicit rider confirmation; no silent overbooking. |
| `soft_preferences.indoor_outdoor_preference` | enum `indoor`, `outdoor`, `no_preference` | AV-08: soft preference; weather automation deferred. |
| Availability notes | **absent** | AV-09: raw notes are rider-only and never sent to engine/actionable output or scheduling hashes; retention/encryption/support/deletion open before real rider data. |
| Numeric minimum duration | **absent** | AV-05: too-short = availability window shorter than planned session duration; conflict for rider review; no separate numeric training minimum; never silently shorten/lengthen/move. |
| Assessment-count flag | **absent** | AV-07: counting is confirmed scheduling semantics (start/week-8 placeholders count toward `max_sessions_per_week`); protocols remain external-validation placeholders. |

The entire request is `additionalProperties: false`; unknown/extra fields
(including raw notes) are rejected rather than silently dropped. Conflict
handling (AV-06), explicit outside-target confirmation, hard constraints, and
duration fail-closed behavior are application scheduling semantics documented in
`AVAILABILITY_SCHEDULING_DESIGN.md`; JSON Schema alone cannot enforce them.

## Migration policy (proposed)

1. **No silent migration.** Existing confirmed `onboarding-submission` records
   (active contract version `0.1.0-draft`) do not satisfy the new planned
   request fields and must not be rewritten/defaulted into `planning-request`
   records. They remain preserved as-is.
2. **Rider reconfirmation required.** To produce a planning request from an
   existing submission, the application must show and collect/confirm:
   explicit `plan_start_date` (never derived from onboarding `confirmed_at`);
   detected-or-selected IANA timezone with explicit rider confirmation; soft
   weekday targets (all seven keys, `0` no target); inclusive all-day blocked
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
5. **Scheduling remains unimplemented.** After design approval (including the
   scheduling boundary and conflict/result contract), a separate task may
   implement weekly-to-dated scheduling. Scheduling must not post-process
   generated output or mutate approved plans. Production numeric training rules
   remain unchanged.

## Final-candidate migration test matrix (proposed; not yet active)

| Test | Synthetic setup | Expected candidate behavior |
|---|---|---|
| Existing submission alone rejected by new request schema | Current synthetic confirmed onboarding submission without new fields | Fails `planning-request` 0.2.0 (missing `contract_version`, reconfirmation fields, `plan_start_date`, `time_zone`, hard/soft objects). Existing submission stays preserved and blocked. |
| Valid reconfirmed request | `planning-request.synthetic-example.json` (version 0.2.0) | Passes proposed 0.2.0 schema; no runtime/adapter activation. |
| Version mismatch | Missing version, `0.2.0-proposed`, or any version other than `0.2.0` | Rejected; final-candidate version is const `0.2.0`; registration/runtime remains unchanged. |
| Explicit start date required | Omit `plan_start_date`; try setting `confirmed_at` to a valid timestamp | Rejected; `confirmed_at` never substitutes for `plan_start_date` (AV-01). |
| Timezone confirmation required | Omit `rider_confirmed` or set false | Rejected; detected timezone alone is not sufficient (AV-02). |
| Unknown/malformed IANA zone | `iana_id` non-empty but not in IANA database (application check) | Application rejects before scheduling; schema alone checks non-empty string; travel/history semantics remain open. |
| All seven weekday keys required | Omit one of `mon`..`sun` | Rejected by schema; all seven keys required; `0` means no target (AV-03/AV-10). |
| Weekday target zero | All seven keys present, one target `0` | Valid; `0` means no target; soft scheduling semantics still require explicit confirmation for any outside-target session. |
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
| Planned session duration unavailable | Draft rule set has unresolved `session_duration_minutes` or no approved duration source | Fail closed with proposed `PLANNED_SESSION_DURATION_UNAVAILABLE`; no schedule/sessions/workouts/plan; never use weekday target or synthetic fixture duration in production. |
| Deterministic reconfirmation/version | Same confirmed request and rule content repeated; then change confirmed start/constraint and reconfirm | Same IDs/hashes/result; changed canonical input yields new request/schedule/plan IDs; prior approved plan is preserved and never mutated. |
| Active behavior unchanged | Existing engine/contract/web tests with proposed files unregistered | Existing suites remain green; `AVAILABILITY_UNMAPPED` still blocks actionable output; no fixture/rule activation; no weekly-to-dated implementation. |

## Proposed implementation sequence after design approval

1. Eyup completes design review/approval of exact field names, schema ID,
   conflict-result details, and migration tests.
2. Register the approved versioned contract in the active contracts registry,
   examples, and contract tests; keep the result boundary version/review
   explicit.
3. Add application-layer validation/migration/reconfirmation and scheduling
   boundary outside the pure engine, preserving fail-closed actionability until
   scheduling and conflict/result handling are approved.
4. Only then implement weekly-to-dated scheduling under approved semantics; add
   migration/conflict tests and update documentation/issue evidence. Do not
   change production numeric training rules or activate fixtures.

## Proposal validation (observed)

Local checks at this design-review branch (Draft 2020-12 with format checking):

- `planning-request.schema.json`: schema check passed; `0.2.0` synthetic example
  valid; existing onboarding submission rejected; raw notes rejected; missing
  weekday key rejected; zero weekday target valid; wrong (`0.2.0-proposed`)
  version rejected; missing `plan_start_date` rejected; missing
  `time_zone.rider_confirmed` rejected.
- `scheduling-result.schema.json`: schema check passed; synthetic example valid;
  a confirmation marked `confirmed` without `explicit_rider_confirmation: true`
  and `confirmed_at` rejected.
- Reversed blocked range (`start_date > end_date`) is schema-valid because JSON
  Schema cannot enforce ordering; the approved default requires application
  validation to reject it (not implemented in this design PR).
- Existing suites observed: engine `186 passed`, contracts `59 passed`, web
  `16 passed`, web production build succeeded; `git diff --check` passed.
- No active contract schema, rule file, fixture, engine, onboarding adapter
  behavior, or actionability block/classification changed. The only runtime
  source/test edits were stale `AVAILABILITY_UNMAPPED` message wording and its
  corresponding assertion; no blocking behavior changed.

These are proposal checks only; no active contract registry, scheduler, engine
rule, or fixture was changed.

## Open decisions carried forward

- Exact AV-10 field names, final schema ID, conflict-result details, and
  migration-test implementation/approval.
- Timezone changes, travel, and historical-plan behavior.
- Notes retention, encryption, support access, and deletion before real rider
  data.
- Production approved planned-session-duration values/rule-set activation
  (today production draft is unresolved/blocked; not approved by this design
  PR).

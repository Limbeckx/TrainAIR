# AV-10 contract and migration proposal

**Status:** **proposed for Eyup's review — NOT approved, NOT active, NOT implemented.**
This document is the AV-10 contract/migration proposal requested after Eyup's
availability decision record. It does not implement weekly-to-dated scheduling,
change `engine-input`, change the onboarding adapter/actionability safeguard,
activate production rules, or register a new active contract.

Related documents/files:

- Decision record: `docs/engine/AVAILABILITY_DECISIONS.md`
- Proposed schema (unregistered): `docs/contracts/proposals/planning-request.schema.json`
- Synthetic proposed example (unregistered):
  `docs/contracts/proposals/planning-request.synthetic-example.json`

## Why a separate application/request contract

The confirmed availability decisions introduce product semantics that cannot be
represented safely by adding fields to `engine-input.schema.json` or by
changing the existing onboarding submission without migration:

- an explicit rider-confirmed `plan_start_date` (not derived from
  `confirmed_at`);
- a rider-confirmed IANA timezone stored with the plan;
- explicit separation of hard constraints and soft preferences;
- all-day blocked date ranges;
- hard long-ride day, hard maximum sessions per week, and hard indoor-equipment
  capability;
- soft weekday targets and indoor/outdoor preference;
- no raw availability notes in engine/actionable input;
- explicit reconfirmation for existing onboarding submissions rather than silent
  migration.

The proposed contract is a new versioned **application/request** boundary:
`planning-request.schema.json`. A later, separately approved adapter/scheduling
task may translate an approved planning request into dated engine input. Until
then, existing onboarding availability fields remain unmapped, the onboarding
adapter continues to emit `AVAILABILITY_UNMAPPED`, and the actionability
safeguard continues to block actionable output.

## Proposed contract version and registration

- Proposed schema path:
  `docs/contracts/proposals/planning-request.schema.json` (not under the active
  contract list).
- Proposed `x-contract-version`: `0.2.0-proposed`.
- Proposed top-level required `contract_version`: const `"0.2.0-proposed"`.
- Proposed `$id`: `https://schema.trainair.local/proposals/planning-request.schema.json`
  (proposal namespace; final ID/version require review).
- The schema is deliberately **not** added to `trainair_contracts.CONTRACTS`,
  `docs/contracts/tests/test_contracts.py`, or the web/engine runtime until
  approved. The existing 13 active contracts and their tests are unchanged.

**Open review points for AV-10:** exact field names, final semantic/schema
version string, whether top-level `contract_version` is retained, final `$id`,
whether blocked-date end boundaries are inclusive, whether all seven weekday
keys are required, whether 7 is the final maximum-sessions bound, whether FTP
assessments count toward the cap, and the final migration test set.

## Proposed fields (diff summary)

| Field | Type / constraint (proposed) | Decision source and notes |
|---|---|---|
| `contract_version` | const `"0.2.0-proposed"` | AV-10 versioned request contract; final version open. |
| `request_id` | UUID pattern | Synthetic/proposed identifier convention. |
| `rider_id` | UUID pattern | Ownership working assumption. |
| `source_submission_id` | UUID pattern | Traceability to the onboarding submission being reconfirmed. |
| `confirmed_at` | UTC ISO timestamp ending `Z` | Explicit reconfirmation timestamp for this request; not a plan start date. |
| `confirmed_by_rider` | const `true` | Explicit reconfirmation/migration gate; no silent migration. |
| `plan_start_date` | ISO date | AV-01: rider explicitly chooses/confirms; `confirmed_at` is never used as start date. |
| `time_zone.iana_id` | non-empty string | AV-02: confirmed IANA timezone; application validates against IANA database (mechanism open). |
| `time_zone.rider_confirmed` | const `true` | AV-02: app may detect, rider must confirm. |
| `hard_constraints.blocked_dates` | array of `{start_date, end_date}` all-day dates | AV-04: all-day blocked dates/ranges; recurring/timed blocks deferred. Boundary semantics open. |
| `hard_constraints.long_ride_day` | enum `mon`..`sun` | AV-07: hard; long ride cannot be moved silently. |
| `hard_constraints.max_sessions_per_week` | integer `1..7` | AV-07: hard cap; upper bound mirrors current prototype validation and is open; assessments-counting open (recommendation: count). |
| `hard_constraints.equipment_capabilities.indoor_setup` | boolean | AV-08: hard capability; if false, indoor sessions cannot be prescribed. |
| `soft_preferences.weekday_targets` | object `mon`..`sun` integer >= 0 | AV-03: soft scheduling targets, not hard upper bounds; any session outside must be explicitly rider-confirmed; no silent overbooking. |
| `soft_preferences.indoor_outdoor_preference` | enum `indoor`, `outdoor`, `no_preference` | AV-08: soft preference; weather automation deferred. |
| Availability notes | **absent** | AV-09: raw notes are rider-only and never sent to engine/actionable output; retention/encryption/support/deletion open before real rider data. |
| Numeric minimum duration | **absent** | AV-05: too-short availability produces a conflict for rider review; no numeric minimum invented; ownership open. |
| Assessment-count flag | **absent** | AV-07 open detail: whether FTP assessments count toward `max_sessions_per_week` remains open; recorded recommendation is they count. |

The entire request is `additionalProperties: false`; unknown/extra fields
(including raw notes) are rejected rather than silently dropped. Conflict
handling (AV-05/AV-06) is confirmed application behavior but is not enforceable
by JSON Schema: hard conflicts must block and ask the rider; soft conflicts must
ask the rider; no silent ranking, shortening, lengthening, or moving of sessions
is allowed.

## Migration policy (proposed)

1. **No silent migration.** Existing confirmed `onboarding-submission`
   records (current active contract version `0.1.0-draft`) do not satisfy the new
   planned request fields and must not be rewritten/defaulted into
   `planning-request` records. They remain preserved as-is.
2. **Rider reconfirmation required.** To produce a planning request from an
   existing submission, the application must show and collect/confirm:
   explicit `plan_start_date` (never derived from onboarding `confirmed_at`);
   detected-or-selected IANA timezone with explicit rider confirmation; soft
   weekday targets; all-day blocked dates/ranges; hard long-ride day, hard
   maximum sessions, hard indoor capability; soft indoor/outdoor preference; and
   the notes/privacy notice. The resulting request gets its own `request_id`,
   `source_submission_id`, new `confirmed_at`, and `confirmed_by_rider: true`.
3. **Existing onboarding records remain blocked.** Until reconfirmed under the
   approved contract and scheduling design, existing records continue to
   produce `AVAILABILITY_UNMAPPED` and cannot produce actionable output; there
   is no fallback to dates inferred from `confirmed_at` or UTC weekday guesses.
4. **Notes stay rider-only.** Raw `availability_notes` are not copied into the
   planning request, engine input, or actionable output. Storage retention,
   encryption, support access, and deletion require a separate privacy decision
   before collecting real rider data.
5. **Scheduling remains unimplemented.** After approval of this proposal (and
   any required conflict/result contract), a separate task may implement
   weekly-to-dated scheduling. It must preserve AV-03/AV-05/AV-06/AV-07/AV-08
   semantics and must not invent a numeric minimum duration or silent
   overbooking. Production numeric training rules remain unchanged.

## Proposed migration test matrix (for review; not yet active)

| Test | Proposed synthetic setup | Expected proposal behavior |
|---|---|---|
| Existing submission alone rejected by new request schema | Current synthetic confirmed onboarding submission without new fields | Fails `planning-request` (missing `contract_version`, reconfirmation fields, `plan_start_date`, `time_zone`, hard/soft objects). Existing submission stays preserved and blocked. |
| Valid reconfirmed request | `planning-request.synthetic-example.json` | Passes proposed schema; no runtime/adapter activation. |
| Explicit start date required | Omit `plan_start_date`; try setting `confirmed_at` to a valid timestamp | Rejected; `confirmed_at` never substitutes for `plan_start_date`. |
| Timezone confirmation required | Omit `rider_confirmed` or set false | Rejected; detected timezone alone is not sufficient. |
| Unknown/malformed IANA zone | `iana_id` non-empty but not in IANA database (application check) | Application rejects before scheduling; schema alone only checks non-empty string; validation mechanism remains open. |
| Notes never accepted | Add `availability_notes`/raw notes to request | Rejected by `additionalProperties: false`; notes stay rider-only. |
| Hard capability false | `indoor_setup: false` | Schema valid; future scheduler must not prescribe indoor sessions (application behavior test). |
| Soft targets outside confirmation | Weekday target minutes lower than proposed session (future scheduling test) | Any session outside stated minutes requires explicit rider confirmation; no silent overbooking. |
| Too-short window | Availability window below proposed future minimum policy | Conflict for rider review; no silent shorten/lengthen/move; ownership/value of minimum remains open. |
| Hard conflict | Blocked date/long-ride/cap conflict | Scheduling blocked and rider asked to adjust; no silent relaxation. |
| Soft conflict | Competing soft preferences | Rider asked; no silent ranking. |
| Assessment cap detail | Assessment scheduled in a week | Open detail: whether it counts toward `max_sessions_per_week`; recommendation: count; no implementation until decided. |
| Version mismatch/unknown field | Wrong `contract_version` or extra field | Rejected; final version string/field naming remains proposed. |
| Active behavior unchanged | Existing engine/contract/web tests with proposed files unregistered | Existing suites remain green; `AVAILABILITY_UNMAPPED` still blocks actionable output; no fixture/rule activation. |

## Proposed implementation sequence after approval

1. Eyup reviews and approves/edits proposed schema fields/version, range
   semantics, and migration tests (including records of open details).
2. Register the approved versioned contract in the active contracts registry,
   examples, and contract tests; decide schema ID/versioning.
3. Add application-layer validation/migration/reconfirmation code outside the
   pure engine, preserving fail-closed actionability until scheduling and any
   conflict/result boundary are approved.
4. Only then implement weekly-to-dated scheduling under approved semantics; add
   migration/conflict tests and update documentation/issue evidence. Do not
   change production numeric training rules or activate fixtures.

## Local proposal validation (observed)

The proposed schema was checked locally with Draft 2020-12 validation against
the synthetic example: schema check passed, the synthetic example passed, the
existing onboarding submission was rejected by the new request contract (missing
new required fields), raw `availability_notes` were rejected, missing
`plan_start_date` was rejected, and missing `time_zone.rider_confirmed` was
rejected. These are proposal checks only; no active contract registry,
adapter, scheduler, engine rule, or fixture was changed.

## Open decisions carried forward

- Exact AV-10 field names, top-level version field, final schema/contract
  version string, `$id`, and registration strategy.
- Blocked-date boundary inclusivity, ordering enforcement, and single-day
  representation.
- What exactly counts as “too short” without inventing a training minimum, and
  ownership of any numeric minimum.
- Whether FTP assessments count toward the hard `max_sessions_per_week` cap
  (recorded recommendation: yes).
- Notes retention, encryption, support access, and deletion before real rider
  data.
- Timezone changes, travel, and historical-plan behavior.
- Exact representation/contract for hard/soft conflict results and rider
  confirmation UX.
- Migration test implementation and approval; no migration implementation is
  claimed here.

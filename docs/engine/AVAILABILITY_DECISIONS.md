# Availability decision document

**Status:** Eyup approved the PR #54 design
(https://github.com/Limbeckx/TrainAIR/pull/54#issuecomment-8126048656, merge
commit `fcf7cb9d1eea00b1dfb13567ac6576de5c39ee68cf4db4f255eee7c1758d29f1`).
The approved application contracts are active: `planning-request` **0.4.0** and
`scheduling-result` **0.2.0** with final schema IDs. Application validation and
synthetic-only scheduling mechanics are implemented; production engine
generation/scheduling is not integrated, and runtime `ready_for_engine` remains
unreachable until a separate resolved-slot engine-input contract is approved.

**AV-01, AV-05, AV-06, and AV-07 are confirmed.** **AV-02, AV-03, AV-04, AV-08,
AV-09, and AV-10 are confirmed-with-open-detail**, retaining genuinely open
notes privacy, future engine-contract/production-duration details, and the
removed timezone requirement. **AV-10 approved defaults:** version `0.4.0`; inclusive blocked-date
ranges; single-day blocks use `start_date == end_date`; application validation
rejects `start_date > end_date`; all seven weekday keys are required, with positive
minutes meaning an available soft target and `0` meaning unavailable/no placement.

No production weekly-to-dated engine integration is implemented, and no
production training rule is activated. The active `engine-input` contract was
revised to 0.2.0-draft for required structured experience and removal of the
legacy recent-riding fields.

Related approved design and active contract files:

- `AV10_CONTRACT_MIGRATION_PROPOSAL.md`
- `AV10` scheduling design: `AVAILABILITY_SCHEDULING_DESIGN.md`
- Active schema: `docs/contracts/planning-request.schema.json` (`0.4.0`)
- Active engine input: `docs/contracts/engine-input.schema.json` (`0.2.0-draft`)
- Active schema: `docs/contracts/scheduling-result.schema.json` (`0.2.0`)
- Synthetic examples: `docs/contracts/examples/planning-request.synthetic-example.json`,
  `scheduling-result.synthetic-example.json`,
  `scheduling-result.ready-for-engine.synthetic-example.json`
- Application boundary: `src/trainair_scheduling.py`

## Current state (unchanged by this decision record)

- Onboarding collects `availability_minutes` by weekday (`mon`–`sun`),
  `long_ride_day`, `max_sessions_per_week`, `preference`, and
  `availability_notes` (`apps/web/src/OnboardingFlow.jsx`).
- `engine-input.schema.json` currently models `availability` as dated entries:
  `[{ "date": "YYYY-MM-DD", "duration_minutes": integer }]`. The current engine
  ignores `engine-input.availability` and generates sessions from fixed
  `synthetic_plan` dates; see `AVAILABILITY_SCHEDULING_DESIGN.md`.
- `src/trainair_onboarding.py` omits weekly availability fields from
  `engine-input`, emits `AVAILABILITY_UNMAPPED`, preserves the original
  submission, and does not include `availability` in mapped input.
- `src/trainair_actionability.py` blocks actionable output while
  `AVAILABILITY_UNMAPPED` remains an unresolved `requires_product_decision`
  diagnostic. Blocking behavior is unchanged until approved implementation.
- No weekly-to-dated scheduling mapping is implemented by this decision record.

## Decision register

| ID | Decision | Status | Recorded choice |
|---|---|---|---|
| AV-01 | Plan start date | **confirmed** | The rider explicitly chooses or confirms the plan start date. Onboarding confirmation time is **not** used as the start date. |
| AV-02 | Rider timezone and IANA representation | **removed in 0.4.0** | Scheduling is day-level only (civil dates/weekday names); no clock-time/hourly placement is planned, no timezone is stored, and `time_zone` / `time_zone_iana` are removed from the active contracts. |
| AV-03 | Hard availability versus soft preferences | **confirmed-with-open-detail** | Hard constraints and soft preferences are separate. Weekday available minutes are soft scheduling targets, not hard upper bounds. All seven weekday keys are required, with `0` meaning unavailable/no placement (positive minutes = available soft target). |
| AV-04 | Blocked dates and fixed commitments | **confirmed-with-open-detail** | Support all-day blocked dates and date ranges. Ranges are inclusive; single-day blocks use `start_date == end_date`; application validation rejects `start_date > end_date`. Recurring commitments and timed blocks are deferred. |
| AV-05 | Too-short availability window | **confirmed** | “Too short” means the availability window is shorter than the planned session duration. Produce a conflict for rider review. Never silently shorten, lengthen, or move the session. No separate numeric training minimum is introduced. |
| AV-06 | Conflict handling and priority | **confirmed** | Hard-constraint conflicts block scheduling and ask the rider to adjust. Soft-preference conflicts also ask the rider rather than applying a silent ranking. |
| AV-07 | Long-ride day and maximum sessions | **confirmed** | Long-ride day and maximum sessions are both hard. The long ride cannot be moved silently, and the session cap cannot be exceeded. Start and week-8 FTP assessment placeholders count toward `max_sessions_per_week`; their protocols remain external-validation placeholders. |
| AV-08 | Indoor/outdoor preference | **confirmed-with-open-detail** | Equipment capability is hard: if no indoor setup exists, indoor sessions cannot be prescribed. Indoor/outdoor preference is otherwise soft. Weather automation is deferred. |
| AV-09 | Availability notes: necessity and privacy | **confirmed-with-open-detail** | Raw notes are rider-only and never sent to the engine or actionable output. Retention, encryption, support access, and deletion behavior remain open and must be decided before real rider data is collected. |
| AV-10 | Versioned request contract and migration | **confirmed-with-open-detail** | Introduce a versioned application/request contract. Approved defaults: active version `0.4.0`, inclusive blocked ranges, single-day `start_date == end_date`, application rejection of `start_date > end_date`, and all seven weekday keys required with `0` meaning unavailable/no placement (positive minutes = available soft target). Existing submissions must be reconfirmed rather than silently migrated. Active contracts: `planning-request` 0.4.0, `engine-input` 0.2.0-draft, and `scheduling-result` 0.2.0. Remaining open details are notes privacy and future resolved-slot engine-input/production-duration approval; timezone was removed in 0.4.0. |

## Combined rule

Because weekday minutes are soft and soft conflicts require rider involvement,
**any session outside the stated available minutes must be shown for explicit
rider confirmation**. “Soft” must not become silent overbooking.

## Recorded decisions in detail

### AV-01 — Plan start date (confirmed)

The rider explicitly chooses or confirms `plan_start_date`. The onboarding
`confirmed_at` timestamp remains an audit/confirmation timestamp and is **not**
used as the plan start date. No automatic date derivation is approved.

### AV-02 — Rider timezone and IANA representation (removed in 0.4.0)

The day-level simplification follow-up removed the IANA timezone field and the
`time_zone` object from `planning-request` 0.4.0; `scheduling-result` 0.2.0
removes `time_zone_iana`. Plans are scheduled by civil date and weekday only,
not by clock time or hourly slots. Requests carrying `time_zone` are rejected
and must be reconfirmed.

### AV-03 — Hard availability versus soft preferences (confirmed-with-open-detail)

Hard constraints and soft preferences are separate. Weekday available minutes
are **soft scheduling targets**, not hard upper bounds. All seven weekday keys
(`mon`–`sun`) are required; `0` means unavailable/no placement (positive minutes = available soft target). This combines with the combined
rule above: any session outside stated minutes requires explicit rider
confirmation; it is never silently scheduled. Result invariants are finalized in
the active `scheduling-result` 0.2.0 contract; remaining open details are limited
to future engine and privacy work.

### AV-04 — Blocked dates and fixed commitments (confirmed-with-open-detail)

All-day blocked dates and date ranges are supported. The approved active
semantics are:

- `end_date` is **inclusive**;
- a single-day block uses `start_date == end_date`;
- application validation rejects `start_date > end_date`;
- recurring commitments and timed blocks are deferred.

### AV-05 — Too-short availability window (confirmed)

“Too short” means the **availability window is shorter than the planned session
duration**. A too-short window produces a **conflict for rider review**. The
application must not silently shorten, lengthen, or move the session. **No
separate numeric training minimum is introduced.** Planned-session-duration
source and fail-closed behavior are defined in
`AVAILABILITY_SCHEDULING_DESIGN.md`; unresolved/unapproved production durations
block scheduling rather than inventing a duration.

### AV-06 — Conflict handling and priority (confirmed)

Hard-constraint conflicts **block scheduling** and ask the rider to adjust.
Soft-preference conflicts also **ask the rider** rather than applying a silent
ranking. No silent priority/ranking is approved. The active versioned
conflict/rider-confirmation result boundary is in
`AVAILABILITY_SCHEDULING_DESIGN.md` and
`docs/contracts/scheduling-result.schema.json` (version 0.2.0).

### AV-07 — Preferred long-ride day and maximum sessions (confirmed)

`long_ride_day` and `max_sessions_per_week` are both **hard constraints**.
The long ride cannot be moved silently, and the session cap cannot be exceeded.
**Start and week-8 FTP assessment placeholders count toward
`max_sessions_per_week`.** Their protocols remain **external-validation
placeholders**; no protocol, dose, or FTP-testing instruction is invented here.
No assessment-count field is added to the request schema; the counting rule is
scheduling semantics.

### AV-08 — Indoor/outdoor preference (confirmed-with-open-detail)

Equipment capability is **hard**: when `indoor_setup` is false/no indoor setup
exists, indoor sessions cannot be prescribed. Indoor/outdoor preference is
otherwise **soft**. Weather automation is **deferred**.

### AV-09 — Availability notes: necessity and privacy (confirmed-with-open-detail)

Raw availability notes are **rider-only** and are never sent to the engine or
actionable output. Retention, encryption, support access, and deletion behavior
remain **open** and must be decided before real rider data is collected. Notes
are deliberately omitted from the active planning-request contract and from
deterministic scheduling hashes/IDs.

### AV-10 — Versioned request contract and migration (confirmed-with-open-detail)

Introduce a versioned application/request contract. Existing confirmed
submissions must be **reconfirmed** by the rider rather than silently migrated.
**Approved defaults:** version `0.4.0`; inclusive blocked-date ranges; single-day
blocks use `start_date == end_date`; application validation rejects
`start_date > end_date`; all seven weekday keys are required, with positive
minutes meaning available soft target and `0` meaning unavailable/no placement;
`time_zone` is removed (day-level scheduling, no clock-time/hourly placement). The approved active contract is
`docs/contracts/planning-request.schema.json` (`$id`
`https://schema.trainair.local/planning-request.schema.json`,
`contract_version: "0.4.0"`), with explicit `plan_start_date`, structured
experience, separated `hard_constraints` and `soft_preferences`, and no raw
notes. The companion active result contract is
`docs/contracts/scheduling-result.schema.json` (`$id`
`https://schema.trainair.local/scheduling-result.schema.json`, version `0.2.0`).
**Remaining open details:** notes privacy/retention, future resolved-slot
engine-input contract, and production planned-session-duration approval (the
current production draft remains unresolved/blocked; only synthetic test-only
mechanics are implemented).

See `AV10_CONTRACT_MIGRATION_PROPOSAL.md`,
`AVAILABILITY_SCHEDULING_DESIGN.md`, and `src/trainair_scheduling.py`.

## Details still needing specification

- Future resolved-slot engine-input contract and production planned-session
  duration approval (runtime `ready_for_engine` is intentionally unreachable).
- Notes retention, encryption, support access, and deletion.

## Approval status

| Item | Status |
|---|---|
| AV-01, AV-05, AV-06, AV-07 | Confirmed |
| AV-03, AV-04, AV-08, AV-09, AV-10 | Confirmed-with-open-detail (only privacy and future engine-contract/production-duration details remain) |
| AV-02 timezone | Removed in 0.4.0; day-level scheduling only |
| Approved active application contracts | `planning-request` 0.4.0, `engine-input` 0.2.0-draft, and `scheduling-result` 0.2.0 registered with final schema IDs |
| Application validation and synthetic-only scheduling mechanics | Implemented outside the pure engine; `ready_for_engine` gated/unreachable |
| Production weekly-to-dated engine integration | Not implemented; no production duration/rule activation |
| Engine/onboarding behavior | Pure engine selects documented structured-experience profiles; `engine-input` 0.2.0-draft removes legacy inputs; `AVAILABILITY_UNMAPPED` still blocks actionable output |

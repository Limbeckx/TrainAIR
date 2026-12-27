# Availability decision document

**Status:** decisions recorded from Eyup's consolidated record and follow-up
decisions. These are **product choices**, not implemented scheduling behavior.
**AV-01, AV-05, AV-06, and AV-07 are confirmed.** **AV-02, AV-03, AV-04, AV-08,
AV-09, and AV-10 are confirmed-with-open-detail**, with the remaining open
details narrowed below. **AV-10 approved defaults:** final-candidate version
`0.2.0`; inclusive blocked-date ranges; single-day blocks use
`start_date == end_date`; application validation rejects
`start_date > end_date`; all seven weekday keys are required, with `0` meaning
no target. AV-10 remains **confirmed-with-open-detail** for remaining exact
field, schema-ID, and conflict-result details. Timezone travel/history and notes
privacy remain open.

No weekly-to-dated availability mapping is implemented, no active
`engine-input` contract is changed, and no production training rule is
activated.

Related design-review documents:

- `AV10_CONTRACT_MIGRATION_PROPOSAL.md`
- `AVAILABILITY_SCHEDULING_DESIGN.md`
- Unregistered final-candidate schema:
  `docs/contracts/proposals/planning-request.schema.json` (`0.2.0`)
- Unregistered conflict/result boundary proposal:
  `docs/contracts/proposals/scheduling-result.schema.json`

The final-candidate schema, conflict/result boundary, migration plan, and
scheduling design remain **unmerged review proposals pending design approval and
registration**.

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
| AV-02 | Rider timezone and IANA representation | **confirmed-with-open-detail** | The app may detect the timezone, but the rider must confirm it. Store the confirmed IANA timezone with the plan. Travel and historical-plan behavior remain open. |
| AV-03 | Hard availability versus soft preferences | **confirmed-with-open-detail** | Hard constraints and soft preferences are separate. Weekday available minutes are soft scheduling targets, not hard upper bounds. All seven weekday keys are required, with `0` meaning no target. |
| AV-04 | Blocked dates and fixed commitments | **confirmed-with-open-detail** | Support all-day blocked dates and date ranges. Ranges are inclusive; single-day blocks use `start_date == end_date`; application validation rejects `start_date > end_date`. Recurring commitments and timed blocks are deferred. |
| AV-05 | Too-short availability window | **confirmed** | “Too short” means the availability window is shorter than the planned session duration. Produce a conflict for rider review. Never silently shorten, lengthen, or move the session. No separate numeric training minimum is introduced. |
| AV-06 | Conflict handling and priority | **confirmed** | Hard-constraint conflicts block scheduling and ask the rider to adjust. Soft-preference conflicts also ask the rider rather than applying a silent ranking. |
| AV-07 | Long-ride day and maximum sessions | **confirmed** | Long-ride day and maximum sessions are both hard. The long ride cannot be moved silently, and the session cap cannot be exceeded. Start and week-8 FTP assessment placeholders count toward `max_sessions_per_week`; their protocols remain external-validation placeholders. |
| AV-08 | Indoor/outdoor preference | **confirmed-with-open-detail** | Equipment capability is hard: if no indoor setup exists, indoor sessions cannot be prescribed. Indoor/outdoor preference is otherwise soft. Weather automation is deferred. |
| AV-09 | Availability notes: necessity and privacy | **confirmed-with-open-detail** | Raw notes are rider-only and never sent to the engine or actionable output. Retention, encryption, support access, and deletion behavior remain open and must be decided before real rider data is collected. |
| AV-10 | Versioned request contract and migration | **confirmed-with-open-detail** | Introduce a versioned application/request contract. Approved defaults: final-candidate version `0.2.0`, inclusive blocked ranges, single-day `start_date == end_date`, application rejection of `start_date > end_date`, and all seven weekday keys required with `0` meaning no target. Existing submissions must be reconfirmed rather than silently migrated. Exact field, schema-ID, and conflict-result details remain open. |

## Combined rule

Because weekday minutes are soft and soft conflicts require rider involvement,
**any session outside the stated available minutes must be shown for explicit
rider confirmation**. “Soft” must not become silent overbooking.

## Recorded decisions in detail

### AV-01 — Plan start date (confirmed)

The rider explicitly chooses or confirms `plan_start_date`. The onboarding
`confirmed_at` timestamp remains an audit/confirmation timestamp and is **not**
used as the plan start date. No automatic date derivation is approved.

### AV-02 — Rider timezone and IANA representation (confirmed-with-open-detail)

The application may detect a timezone suggestion, but the rider must confirm
it. The confirmed **IANA timezone** identifier is stored with the plan (for
example `Europe/Amsterdam`). The proposed schema uses a `time_zone` object with
`iana_id` and `rider_confirmed: true`, with application-boundary validation
against the IANA database. **Open:** travel behavior and historical-plan
timezone behavior; exact field naming is part of AV-10.

### AV-03 — Hard availability versus soft preferences (confirmed-with-open-detail)

Hard constraints and soft preferences are separate. Weekday available minutes
are **soft scheduling targets**, not hard upper bounds. All seven weekday keys
(`mon`–`sun`) are required; `0` means no target. This combines with the combined
rule above: any session outside stated minutes requires explicit rider
confirmation; it is never silently scheduled. Exact soft-conflict result fields
remain part of the AV-10 conflict-result details.

### AV-04 — Blocked dates and fixed commitments (confirmed-with-open-detail)

All-day blocked dates and date ranges are supported. The approved candidate
semantics are:

- `end_date` is **inclusive**;
- a single-day block uses `start_date == end_date`;
- application validation rejects `start_date > end_date`;
- recurring commitments and timed blocks are deferred.

Exact field naming and schema ID remain under AV-10 review.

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
ranking. No silent priority/ranking is approved. The proposed versioned
conflict/rider-confirmation result boundary is in
`AVAILABILITY_SCHEDULING_DESIGN.md` and
`docs/contracts/proposals/scheduling-result.schema.json`; exact result fields and
schema ID remain open under AV-10.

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
are deliberately omitted from the proposed planning-request contract and from
deterministic scheduling hashes/IDs.

### AV-10 — Versioned request contract and migration (confirmed-with-open-detail)

Introduce a versioned application/request contract. Existing confirmed
submissions must be **reconfirmed** by the rider rather than silently migrated.
**Approved defaults:** final-candidate version `0.2.0`; inclusive blocked-date
ranges; single-day blocks use `start_date == end_date`; application validation
rejects `start_date > end_date`; all seven weekday keys are required, with `0`
meaning no target. The final-candidate unregistered schema uses
`contract_version: "0.2.0"` and `x-contract-version: "0.2.0"`, explicit
`plan_start_date`, confirmed `time_zone`, separated `hard_constraints` and
`soft_preferences`, and no raw notes. **Remaining AV-10 open details:** exact
field names, final schema ID, conflict-result details, and migration-test
implementation/approval. The schema remains unregistered until design approval;
no runtime or active-contract behavior is changed.

See `AV10_CONTRACT_MIGRATION_PROPOSAL.md`,
`AVAILABILITY_SCHEDULING_DESIGN.md`, and
`docs/contracts/proposals/planning-request.schema.json`.

## Details still needing specification

- Exact AV-10 field names, final schema ID, conflict-result details, and
  migration-test implementation/approval.
- Timezone changes, travel, and historical-plan behavior.
- Notes retention, encryption, support access, and deletion.

Resolved and no longer open:

- “Too short” is defined as availability window shorter than planned session
  duration (AV-05 confirmed).
- Start and week-8 FTP assessment placeholders count toward
  `max_sessions_per_week`; protocols stay external-validation placeholders
  (AV-07 confirmed).
- Final-candidate request version `0.2.0`, inclusive blocked-date ranges,
  single-day `start_date == end_date`, `start_date > end_date` rejection, and
  seven required weekday keys with `0` meaning no target (AV-10 defaults).

## Approval status

| Item | Status |
|---|---|
| AV-01, AV-05, AV-06, AV-07 | Confirmed |
| AV-02, AV-03, AV-04, AV-08, AV-09, AV-10 | Confirmed-with-open-detail |
| Final-candidate planning-request version `0.2.0` | Approved default; schema unregistered/pending design approval |
| Weekly-to-dated scheduling implementation | Not started; design proposal pending approval |
| Active contract/engine/actionability behavior | Unchanged; `AVAILABILITY_UNMAPPED` remains unresolved and blocks actionable output |

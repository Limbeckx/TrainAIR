# Availability decision document

**Status:** decisions recorded from Eyup's consolidated decision record. These
are **product choices, not yet implemented**. `AV-01` and `AV-06` are
**confirmed**; the remaining items are **confirmed-with-open-detail** as noted
below. No weekly-to-dated availability mapping is implemented, no engine-input
or active contract schema is changed, and no production training rule is
activated.

Related proposal for review: `AV10_CONTRACT_MIGRATION_PROPOSAL.md` and the
unregistered draft schema `docs/contracts/proposals/planning-request.schema.json`.
The exact AV-10 contract/schema version and migration tests remain proposed
until Eyup reviews that diff.

## Current state (unchanged by this decision record)

- Onboarding collects `availability_minutes` by weekday (`mon`–`sun`),
  `long_ride_day`, `max_sessions_per_week`, `preference`, and
  `availability_notes` (`apps/web/src/OnboardingFlow.jsx`).
- `engine-input.schema.json` currently models `availability` as dated entries:
  `[{ "date": "YYYY-MM-DD", "duration_minutes": integer }]`.
- `src/trainair_onboarding.py` omits weekly availability fields from
  `engine-input`, emits `AVAILABILITY_UNMAPPED`, preserves the original
  submission, and does not include `availability` in mapped input.
- `src/trainair_actionability.py` blocks actionable output while
  `AVAILABILITY_UNMAPPED` remains an unresolved `requires_product_decision`
  diagnostic. This stays fail-closed until the AV-10 proposal is approved and
  implemented.
- No weekly-to-dated scheduling mapping is implemented by this decision record.

## Decision register

| ID | Decision | Status | Recorded choice |
|---|---|---|---|
| AV-01 | Plan start date | **confirmed** | The rider explicitly chooses or confirms the plan start date. Onboarding confirmation time is **not** used as the start date. |
| AV-02 | Rider timezone and IANA representation | **confirmed-with-open-detail** | The app may detect the timezone, but the rider must confirm it. Store the confirmed IANA timezone with the plan. Travel and historical-plan behavior remain open. |
| AV-03 | Hard availability versus soft preferences | **confirmed-with-open-detail** | Hard constraints and soft preferences are separate. Weekday available minutes are soft scheduling targets, not hard upper bounds. |
| AV-04 | Blocked dates and fixed commitments | **confirmed-with-open-detail** | Support all-day blocked dates and date ranges. Recurring commitments and timed blocks are deferred. |
| AV-05 | Minimum session duration | **confirmed-with-open-detail** | A too-short availability window produces a conflict for rider review. The app must not silently shorten, lengthen, or move the session. Ownership of any future numeric minimum remains open. |
| AV-06 | Conflict handling and priority | **confirmed** | Hard-constraint conflicts block scheduling and ask the rider to adjust. Soft-preference conflicts also ask the rider rather than applying a silent ranking. |
| AV-07 | Long-ride day and maximum sessions | **confirmed-with-open-detail** | Long-ride day and maximum sessions are both hard. The long ride cannot be moved silently, and the session cap cannot be exceeded. Whether assessments count toward the cap remains open; recommendation: they count. |
| AV-08 | Indoor/outdoor preference | **confirmed-with-open-detail** | Equipment capability is hard: if no indoor setup exists, indoor sessions cannot be prescribed. Indoor/outdoor preference is otherwise soft. Weather automation is deferred. |
| AV-09 | Availability notes: necessity and privacy | **confirmed-with-open-detail** | Raw notes are rider-only and never sent to the engine or actionable output. Retention, encryption, support access, and deletion behavior remain open and must be decided before real rider data is collected. |
| AV-10 | Versioned request contract and migration | **confirmed-with-open-detail** | Introduce a versioned application/request contract. Existing submissions must be reconfirmed rather than silently migrated. The exact schema remains proposed until Eyup reviews the agent's contract diff. |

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
example `Europe/Amsterdam`). **Open:** travel behavior and historical-plan
timezone behavior. The AV-10 proposal uses a `time_zone` object with
`iana_id` and `rider_confirmed: true`, with application-boundary validation
against the IANA database; final field names/semantics remain proposed.

### AV-03 — Hard availability versus soft preferences (confirmed-with-open-detail)

Hard constraints and soft preferences are separate. Weekday available minutes
are **soft scheduling targets**, not hard upper bounds. This combines with the
combined rule above: any session outside stated minutes requires explicit rider
confirmation; it is never silently scheduled.

### AV-04 — Blocked dates and fixed commitments (confirmed-with-open-detail)

All-day blocked dates and date ranges are supported. Recurring commitments and
timed blocks are deferred. The proposal represents `blocked_dates` as all-day
`{start_date, end_date}` ranges; range-boundary/inclusivity semantics and
single-day representation remain part of the AV-10 contract review.

### AV-05 — Minimum session duration (confirmed-with-open-detail)

A too-short availability window produces a **conflict for rider review**.
The application must not silently shorten, lengthen, or move the session.
Ownership of any future numeric minimum remains **open**; no numeric minimum is
invented in the proposal or contract. “Too short” still needs specification
without inventing a training minimum.

### AV-06 — Conflict handling and priority (confirmed)

Hard-constraint conflicts **block scheduling** and ask the rider to adjust.
Soft-preference conflicts also **ask the rider** rather than applying a silent
ranking. No silent priority/ranking is approved. Conflict result/error
representation in the future request/scheduling boundary remains part of the
AV-10 proposal review.

### AV-07 — Preferred long-ride day and maximum sessions (confirmed-with-open-detail)

`long_ride_day` and `max_sessions_per_week` are both **hard constraints**.
The long ride cannot be moved silently, and the session cap cannot be exceeded.
Whether assessments count toward the hard cap remains **open**; the recorded
recommendation is that they count. No assessment-count field or rule is
implemented until that detail is approved.

### AV-08 — Indoor/outdoor preference (confirmed-with-open-detail)

Equipment capability is **hard**: when `indoor_setup` is false/no indoor setup
exists, indoor sessions cannot be prescribed. Indoor/outdoor preference is
otherwise **soft**. Weather automation is **deferred**.

### AV-09 — Availability notes: necessity and privacy (confirmed-with-open-detail)

Raw availability notes are **rider-only** and are never sent to the engine or
actionable output. Retention, encryption, support access, and deletion behavior
remain **open** and must be decided before real rider data is collected. Notes
are deliberately omitted from the proposed planning-request contract.

### AV-10 — Versioned request contract and migration (confirmed-with-open-detail)

Introduce a versioned application/request contract. Existing confirmed
submissions must be **reconfirmed** by the rider rather than silently migrated.
The proposal below uses a proposed `contract_version: "0.2.0-proposed"`,
`contract_version`/`x-contract-version` metadata, `source_submission_id`, new
explicit rider confirmation fields, explicit `plan_start_date`, confirmed
`time_zone`, separated `hard_constraints` and `soft_preferences`, and no raw
notes. **Exact fields, final version string, schema ID/version, range
semantics, and migration tests remain proposed until Eyup reviews the contract
diff.**

See `AV10_CONTRACT_MIGRATION_PROPOSAL.md` and
`docs/contracts/proposals/planning-request.schema.json`.

## Details still needing specification

- What exactly counts as “too short” without inventing a training minimum.
- Whether FTP assessments count toward the hard `max_sessions_per_week` cap
  (recorded recommendation: they count).
- Notes retention, encryption, support access, and deletion.
- Timezone changes, travel, and historical-plan behavior.
- Exact AV-10 fields, schema version, and migration tests.

## Approval status

| Item | Status |
|---|---|
| AV-01, AV-06 | Confirmed |
| AV-02, AV-03, AV-04, AV-05, AV-07, AV-08, AV-09, AV-10 | Confirmed-with-open-detail |
| Weekly-to-dated scheduling implementation | Not started; requires AV-10 proposal approval |
| Active contract/engine/actionability behavior | Unchanged; `AVAILABILITY_UNMAPPED` remains unresolved and blocks actionable output |

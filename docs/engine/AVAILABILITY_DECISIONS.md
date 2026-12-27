# Availability decision document

**Status:** every item below is **OPEN**. This document proposes options and
recommendations for Eyup's decision; it does **not** implement weekly-to-dated
availability mapping, change any contract, or invent plan-start dates,
timezones, thresholds, or screening behavior.

## Current state

- Onboarding collects `availability_minutes` by weekday (`mon`–`sun`),
  `long_ride_day`, `max_sessions_per_week`, `preference`, and
  `availability_notes` (`apps/web/src/OnboardingFlow.jsx`).
- `engine-input.schema.json` currently models `availability` as dated entries:
  `[{ "date": "YYYY-MM-DD", "duration_minutes": integer }]`. It has no approved
  plan-start-date, timezone, hard/soft constraint, blocked-date, minimum-session,
  or conflict-priority semantics.
- `src/trainair_onboarding.py` omits all weekly availability fields from
  `engine-input`, emits `AVAILABILITY_UNMAPPED` (`status: open`), preserves the
  original submission, and does not include `availability` in mapped input.
- The application safeguard in `src/trainair_actionability.py` classifies
  `AVAILABILITY_UNMAPPED` as `requires_product_decision` and blocks actionable
  output while it remains unresolved. Production rules remain blocked; only
  explicitly named synthetic/test-only mechanics tests exercise the complete
  test-only fixture.

## Decision register

| ID | Decision | Status | Recommendation (proposed, not approved) |
|---|---|---|---|
| AV-01 | Explicit plan start date versus deriving one from `confirmed_at` | **OPEN** | Require an explicit rider-chosen plan start date (or explicit confirmation of a suggested date) before dated scheduling; do not silently derive it from `confirmed_at`. |
| AV-02 | Rider timezone and IANA representation | **OPEN** | Store an explicit IANA timezone identifier (for example `Europe/Amsterdam`) and validate it at the application boundary; do not infer a fixed UTC offset or use UTC weekdays as a silent substitute. |
| AV-03 | Hard availability versus soft preferences | **OPEN** | Represent each scheduling constraint with an explicit type (hard versus soft) rather than combining them into one ambiguous minutes map. |
| AV-04 | Blocked dates and fixed commitments | **OPEN** | Add structured blocked-date ranges/fixed commitments only after defining scope, recurrence, privacy, and conflict rules; preserve free-text notes separately. |
| AV-05 | Minimum session duration | **OPEN** | Do not invent a numeric minimum in this adapter; decide whether a minimum is product/rule configuration and how sub-minimum availability is handled (drop, flag, or block). |
| AV-06 | Conflict priority when requests cannot all be satisfied | **OPEN** | Define an explicit deterministic priority order and return an open/infeasible diagnostic instead of silently overbooking; exact ordering requires product approval. |
| AV-07 | Preferred long-ride day and maximum sessions per week | **OPEN** | Decide whether `long_ride_day` is a soft preference and `max_sessions_per_week` is a hard ceiling or preference; do not treat either as dated availability before that decision. |
| AV-08 | Indoor/outdoor preference | **OPEN** | Treat indoor/outdoor as a planning preference/capability input, not schedule availability; decide its downstream contract before mapping it. |
| AV-09 | Availability notes: necessity and privacy | **OPEN** | Keep free-text notes out of `engine-input` and out of actionable output unless necessity, retention, and access are approved; prefer typed reason codes if structured data is needed later. |
| AV-10 | Proposed contract changes and migration impact | **OPEN** | Approve any schema/contract extensions and versioning before implementing weekly-to-dated mapping; preserve existing submissions and keep them blocked until all required decisions are approved. |

## AV-01 — Explicit plan start date versus deriving from `confirmed_at`

**Status: OPEN.**

Options:

1. **Explicit plan start date (recommended for approval):** rider chooses or
   confirms a start date before the plan is scheduled. `confirmed_at` remains an
   onboarding audit timestamp only.
2. **Derive from `confirmed_at` date:** use the UTC date of confirmation. Simple,
   but treats a confirmation event as a training decision and can be wrong near
   midnight, holidays, travel, or delayed starts.
3. **Derive from first eligible weekday after confirmation:** introduces
   implicit scheduling behavior and depends on timezone and availability rules.
4. **No plan start date yet:** keep availability unmapped and actionable output
   blocked until a start-date decision exists.

Recommendation for consideration: option 1. It is the least surprising and keeps
`confirmed_at` semantically distinct from plan start. This is not approved or
implemented here.

## AV-02 — Rider timezone and IANA timezone representation

**Status: OPEN.**

Options:

1. **Explicit IANA timezone identifier (recommended for approval):** store a
   validated identifier such as `Europe/Amsterdam`, with the rider's consent and
   a defined update path.
2. **Fixed UTC offset:** insufficient across daylight-saving transitions and
   travel.
3. **Infer from browser/device locale:** convenience only; must not be silently
   authoritative for health/scheduling behavior.
4. **UTC-only scheduling:** ambiguous for a rider's local weekdays and blocked
   dates.

Open details: where the timezone lives (rider profile versus submission), schema
validation, defaulting/confirmation behavior, DST handling, travel changes, and
whether historical schedules retain their original timezone. Recommendation for
consideration: explicit IANA identifier plus explicit start date, but no
schema or UI implementation until approved.

## AV-03 — Hard availability versus soft preferences

**Status: OPEN.**

Options:

1. **All availability hard:** risks rejecting riders or producing infeasible
   schedules when preferences are mistaken for constraints.
2. **All availability soft:** risks scheduling outside genuinely unavailable time.
3. **Typed constraints (recommended for approval):** explicit `hard` and `soft`
   constraint records, with rules for conflict reporting and rider confirmation.

Open details: how weekday minutes, long-ride day, and maximum sessions map to
hard/soft types; whether a rider can upgrade/downgrade a preference; and whether
the planner may propose changes only after confirmation. Recommendation for
consideration: typed constraints, with no silent promotion of preferences to
hard constraints.

## AV-04 — Blocked dates and fixed commitments

**Status: OPEN.**

Options:

1. **Individual blocked dates** only (simple, handles vacations/holidays).
2. **Blocked date ranges** with optional labels and time bounds (handles
   travel and recurring commitments).
3. **Recurring weekly fixed commitments** (for example a Wednesday club ride).
4. **Keep only free-text notes** (current prototype limitation; not machine
   schedulable).

Open details: date range boundaries, all-day versus timed blocks, recurrence
rules, whether fixed commitments can be shared with a plan/session, and privacy
of labels/notes. Recommendation for consideration: structured blocked date
ranges first, recurrence only if a concrete product need is approved; keep notes
private and out of `engine-input`.

## AV-05 — Minimum session duration

**Status: OPEN.**

Options:

1. **No minimum threshold** (planner may return unusable tiny sessions).
2. **Product-configured minimum** with explicit source/version.
3. **Rider-confirmable minimum/preference** bounded by product policy.
4. **Rule-set-owned minimum** if it is a training-prescription rule.

Open details: whether below-minimum availability is excluded, rounded, flagged
as diagnostic, or blocks planning; who owns the value; and whether it belongs in
a future contract or training rules. Recommendation for consideration: do not
invent a number in this adapter; decide ownership and handling explicitly. No
numeric training rule is added or changed.

## AV-06 — Conflict priority when requests cannot all be satisfied

**Status: OPEN.**

Options:

1. **Strict hard constraints first, then fail with an explicit infeasible
   diagnostic** when no schedule exists.
2. **Fixed priority order** (for example safety restrictions, hard unavailability,
   fixed commitments, maximum sessions, long-ride preference, indoor/outdoor
   preference).
3. **Rider-ranked preferences** collected in onboarding.
4. **Silent best-effort scheduling** (not recommended; hides conflicts).

Open details: exact ordering, whether feasibility thresholds require external
validation, how conflicts are surfaced for confirmation, and whether a rider can
override a soft preference. Recommendation for consideration: option 1 plus an
explicit deterministic ordering for soft preferences, but no ordering is
approved here.

## AV-07 — Preferred long-ride day and maximum sessions per week

**Status: OPEN.**

Options:

1. **Both are hard constraints** (simple but can conflict with other availability).
2. **Long-ride day soft, maximum sessions hard (recommended for approval):**
   preserve a preferred day while capping weekly sessions.
3. **Both soft preferences** (more flexible but could ignore important limits).
4. **Do not map either yet** until the availability contract is decided.

Open details: validation ranges, how many sessions count toward the maximum,
whether long-ride day can be moved with confirmation, and how these interact
with blocked dates. Recommendation for consideration: maximum sessions as a
hard ceiling subject to decision, long-ride day as a soft preference unless the
rider explicitly marks it fixed.

## AV-08 — Indoor/outdoor preference

**Status: OPEN.**

Options:

1. **Soft session preference** used when choosing session type.
2. **Equipment/capability constraint** (for example no indoor setup available).
3. **Hard availability restriction** for a given date (for example travel).
4. **No mapping yet.**

Open details: relationship to `effort_capabilities.indoor_setup`, weather/season
behavior, and whether it belongs in an availability contract or session
selection. Recommendation for consideration: treat it as a soft preference,
separate from dated availability and from `indoor_setup` capability.

## AV-09 — Availability notes: necessity and privacy

**Status: OPEN.**

Options:

1. **Keep notes local to onboarding only** and never send them to the engine or
   actionable output (recommended for approval until a need is shown).
2. **Store notes encrypted/private for display only**, not machine-parsed.
3. **Typed, bounded reason codes** for scheduling constraints instead of free
   text.
4. **Allow free-text notes in planning input** only after privacy/retention/
   access review.

Open details: necessity, retention period, access (rider/support/future
features), redaction, whether notes can contain health information, and how
deletion requests apply. Recommendation for consideration: do not map raw notes;
if structured scheduling reasons are needed, define typed codes with privacy
review, mark open.

## AV-10 — Proposed contract changes and migration impact

**Status: OPEN.** No schema or contract change is made by this document or the
accompanying safeguard PR.

Candidate changes for approval (not implemented):

1. Add an explicit, validated plan start date to the onboarding/plan request
   boundary (location and field name to be decided; no unapproved property added
   to `engine-input`).
2. Add an explicit IANA timezone field at the rider/profile or onboarding
   boundary, with validation and update semantics.
3. Define how hard/soft availability, blocked dates, minimum session duration,
   conflict priority, long-ride preference, maximum sessions, and indoor/outdoor
   preference are represented—either in a future scheduling contract or in
   approved rule/configuration contracts—without inventing properties in
   `engine-input.schema.json` or changing production numeric rules.
4. Decide whether `availability` dated entries remain the engine-input shape or
   are derived from approved scheduling constraints by a future adapter after
   the decisions above.

Migration impact if approved:

- Existing confirmed submissions lack an explicit plan start date and validated
  timezone. They remain blocked for actionable output by `AVAILABILITY_UNMAPPED`
  and the actionability safeguard; they are not silently defaulted or rewritten.
- Existing `availability_minutes` and related fields stay preserved in
  `preserved_submission`; a future mapper can consume them only after approved
  semantics and contract revisions.
- Any contract extension requires schema review/versioning, contract tests,
  adapter diagnostics updates, and documentation updates; no production numeric
  rule or fixture activation is implied.
- Until approval, keep `AVAILABILITY_UNMAPPED` classified
  `requires_product_decision`, keep mapping weekly-to-dated availability out of
  the adapter, and continue preserving the original onboarding submission.

## Approval needed

Eyup should decide each AV item and explicitly approve any resulting contract
changes before implementation. Until then: **open**, no weekly-to-dated mapping,
and no actionable output that depends on these fields.

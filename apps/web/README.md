# TrainAIR frontend prototype

This directory contains a React + CSS prototype based on the Flowstep
**TrainAIr (v1)** design file. It is a frontend design prototype, not a complete
TrainAIR application.

## Included

- Import-first onboarding wizard with synthetic prefilled data.
- Profile and explicit 18+ eligibility confirmation.
- Contract-aligned goal selection: `event`, `raise_ftp`, `get_fit`, `ride_farther`.
- No “get faster” goal.
- 8 or 12 weeks for non-event goals; duration hidden for `event`.
- Event details (date, distance, elevation, synthetic ambition) only for an event goal.
- Recent riding step is now **Getting the basics in** (step 3 of 5): seven Monday–Sunday
  daily-availability rows (each with an availability checkbox and hours input, showing the calculated
  weekly total), rides per week, longest recent ride, the three-value structured-training-experience
  picklist, Preferred long-ride day, Plan start date, max sessions per week, indoor/outdoor
  preference, optional blocked date ranges, and rider-only notes. Unchecked days are unavailable;
  checked days require positive hours convertible to whole minutes. Recent break and Other training
  are removed from the UI and submitted data. The separate Availability screen and IANA timezone
  input are removed; scheduling is day-level only (no clock-time/hourly placement).
- Effort/equipment fields, including sensors, indoor setup, optional FTP with source/method/date
  provenance when FTP watts are entered, heart rate, weight and terrain.
- Full review screen with explicit confirmation.
- Local JSON API on `127.0.0.1:8787` that delegates to the existing `src/trainair_scheduling.py`
  boundary with the current `planning-request` 0.4.0, `engine-input` 0.2.0-draft, and
  `scheduling-result` 0.2.0 contracts and checked-in synthetic fixtures. It stores nothing and
  generates no engine plan. Structured experience changes actual engine/scheduling session
  template selection (New = 3 week-1 templates, Some = 4, Experienced = 5 in the test-only
  complete fixture) without bypassing availability, caps, blocked dates or confirmations.
- Onboarding-to-calendar flow that posts the explicit planning request and rider decisions, shows
  scheduling conflicts, and lets the rider adjust inputs or explicitly choose/confirm/decline
  returned alternatives. It never silently moves, resizes, ranks or preselects sessions.
- Eight-week calendar view with candidate, selected, confirmed, pending and declined states.
  Assessment placeholders count toward the weekly cap and are no longer given invented dates,
  durations or protocols.
- Browser component tests for the five-step flow, removed Availability screen/timezone, daily-availability
  rows/hour validation and weekly total, structured-experience picklist and request payload, removed
  legacy fields, session-cap conflicts, blocked long rides, invalid inputs, and pending/declined choices.
- Contract-shaped local onboarding submission preview that keeps original imported values separate
  from rider corrections, lists cleared imported keys in `removed_fields`, and marks
  `submission_status: "confirmed"` with a fixed synthetic timestamp.
- Explicit correction-removal convention: cleared FTP/provenance, unknown heart rate/weight, and
  event-goal `duration_weeks` are omitted from effective values and listed in `removed_fields`.
- Event details are filtered to event goals only; event ambition is editable and the synthetic email
  is read-only and labelled.
- Step changes move focus to the step heading and update a polite live region.
- Responsive layout, semantic labels, keyboard-operable native controls, and visible focus states.
- Light and dark theme tokens inspired by Flowstep’s Forest Cadence theme.
- Synthetic rider data only: Sam Example and `sam.example@example.test`.

## Run locally

Start the local JSON API from the repository root using the project Python environment (terminal 1):

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python apps/web/local_api.py
```

If you already have an environment with the dependencies from `pyproject.toml`, activate it and run
`python apps/web/local_api.py` instead. It listens only on `http://127.0.0.1:8787` (override the port
with `TRAINAIR_LOCAL_API_PORT`). Check it with `curl http://127.0.0.1:8787/api/health`.

Start the web app from `apps/web` (terminal 2):

```sh
npm install
npm run dev
```

Vite serves the app on `http://127.0.0.1:5173` and proxies `/api` to the local API. The calendar
currently supports the checked-in 8-week Raise FTP synthetic fixture; it uses fake/synthetic data
and never deploys or writes persisted rider data.

## Verify

```sh
npm test
npm run build
```

From the repository root, verify the Python scheduling boundary and local API too:

```sh
python -m pytest tests/trainair_engine docs/contracts/tests/test_contracts.py -q
```

The web suite covers the standalone goal picker, onboarding flow, daily availability and
structured-experience picklist, and the calendar flow: happy path, cap conflicts, blocked long
rides, invalid inputs, pending/declined choices, explicit alternative selection, and assessment
placeholder/cap messaging. The Python tests verify the local API, contracts, engine profiles and
scheduling boundary against the existing fixtures, including identical-availability different-
experience output, unchecked days receiving no sessions, entered daily hours reaching the
scheduler, and invalid hours being rejected.

## Scope and handoff

- Flowstep file: `c3b2399d-a4bf-4834-8d77-2dabddc9b763`.
- Flowstep chat history confirmed that the DESIGN.md and React screens were canvas
  components, not standalone files; this prototype provides an actual repository implementation.
- The Flowstep MCP file instructions are empty (`null`).
- No deployed backend, authentication, persistence, or plan generation is included. The only server
  is the local JSON API on `127.0.0.1`, which wraps the existing synthetic scheduling boundary and
  keeps no state.
- “Confirm onboarding” emits a local contract-shaped submission object. The calendar step sends an
  explicit planning request to the local API and renders the returned synthetic scheduling result;
  the flow ends at the calendar. No engine plan or actionable output is generated.
- Safety screening is explicitly deferred. The prototype states that qualified review is required
  and does not collect or display clinical screening questions or outcomes.

The mapping step is now implemented by `src/trainair_onboarding.py` and
documented in `docs/engine/ONBOARDING_INTEGRATION.md`: confirmed onboarding
submissions map to schema-valid `engine-input` and are passed to
`ValidatedEngine`. `src/trainair_actionability.py` is the application-layer
safeguard: it blocks actionable output while unresolved availability mapping,
safety, unknown field, or other required open diagnostics remain, and it
withholds generated synthetic/test-only output. The production draft remains
blocked; the synthetic test-only fixture is exercised only in test/proof scope.
The web calendar calls the local scheduling API, which delegates to
`src/trainair_scheduling.py`; the web app does not import or execute engine code.

Availability product decisions are recorded in
`docs/engine/AVAILABILITY_DECISIONS.md`: **AV-01, AV-05, AV-06, and AV-07
confirmed**; **AV-02, AV-03, AV-04, AV-08, AV-09, and AV-10
confirmed-with-open-detail**, with narrower open details listed there. The
day-level simplification follow-up removes the Availability screen and the
IANA timezone field; Preferred long-ride day, Plan start date and the remaining
scheduling basics moved to **Getting the basics in**. Recorded choices include
a rider-confirmed plan start date (not derived from onboarding `confirmed_at`),
separate hard constraints and soft preferences, rider review for hard and soft
conflicts, explicit rider confirmation for sessions outside soft available-minute
targets, too-short window conflicts without silent resizing/moving, and
start/week-8 FTP assessment placeholders counting toward the session cap.
AV-10 approved defaults set active request version `0.4.0`, inclusive blocked
ranges, single-day `start_date == end_date`, rejection of `start_date > end_date`,
required `structured_experience`, and all seven weekday keys required with
positive minutes = available soft target and `0` = unavailable/no placement;
`time_zone` is removed because planning is day-level only. Weekly-to-dated
production mapping is not implemented; pending confirmation/selection is returned
as `confirmation_required` with competing alternatives and no planned slots.
Active application contracts `planning-request` 0.4.0, `engine-input`
0.2.0-draft, and `scheduling-result` 0.2.0 and synthetic-only mechanics are
implemented; structured-experience profiles are documented in
`docs/engine/STRUCTURED_EXPERIENCE.md`; production engine scheduling and runtime
`ready_for_engine` remain unimplemented/gated. See
`docs/engine/AVAILABILITY_SCHEDULING_DESIGN.md` and `src/trainair_scheduling.py`.

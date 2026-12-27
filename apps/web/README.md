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
- Recent riding history with rider corrections.
- Effort/equipment fields, including sensors, indoor setup, optional FTP with source/method/date
  provenance when FTP watts are entered, heart rate, weight and terrain.
- Weekly training availability, long-ride day, maximum sessions, indoor/outdoor preference and
  fixed-commitment notes.
- Full review screen with explicit confirmation.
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

From `apps/web`:

```sh
npm install
npm run dev
```

## Verify

```sh
npm test
npm run build
```

The suite covers the standalone goal picker plus the onboarding flow: adult gate, goal/event/duration
behavior, prefilled corrections, validation, FTP provenance and cleared-field removals, event-goal
filtering, availability, review, explicit confirmation/reset and the emitted submission shape.

## Scope and handoff

- Flowstep file: `c3b2399d-a4bf-4834-8d77-2dabddc9b763`.
- Flowstep chat history confirmed that the DESIGN.md and React screens were canvas
  components, not standalone files; this prototype provides an actual repository implementation.
- The Flowstep MCP file instructions are empty (`null`).
- No backend, authentication, persistence, plan generation, training rules, clinical wording,
  Strava integration, or Karoo integration is included.
- “Confirm onboarding” emits a local contract-shaped submission object for testing only; nothing is
  saved or sent to a server.
- Safety screening is explicitly deferred. The prototype states that qualified review is required
  and does not collect or display clinical screening questions or outcomes.

The mapping step is now implemented by `src/trainair_onboarding.py` and
documented in `docs/engine/ONBOARDING_INTEGRATION.md`: confirmed onboarding
submissions map to schema-valid `engine-input` and are passed to
`ValidatedEngine`. `src/trainair_actionability.py` is the application-layer
safeguard: it blocks actionable output while open availability, safety, unknown
field, or other required open diagnostics remain, and it withholds generated
synthetic/test-only output. The production draft remains blocked; the
synthetic test-only fixture is exercised only in test/proof scope. The web
prototype still only emits the local submission; it does not import or execute
engine code. Availability semantics remain open in
`docs/engine/AVAILABILITY_DECISIONS.md`.

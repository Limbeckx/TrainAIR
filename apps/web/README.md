# TrainAIR frontend prototype

This directory contains a small React + CSS prototype based on the Flowstep
**TrainAIr (v1)** design file. It is a frontend design prototype, not a complete
TrainAIR application.

## Included

- Contract-aligned goal selection: `event`, `raise_ftp`, `get_fit`, `ride_farther`.
- No “get faster” goal.
- 8 or 12 weeks for non-event goals.
- Duration selector hidden for `event`, and `duration_weeks` omitted from event submissions.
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

The test suite covers the four goal IDs, 8/12-week choices, Event behavior, submission
payloads, and synthetic sample data.

## Scope and handoff

- Flowstep file: `c3b2399d-a4bf-4834-8d77-2dabddc9b763`.
- Flowstep chat history confirmed that the DESIGN.md and React screens were canvas
  components, not standalone files; this prototype provides an actual repository implementation.
- The Flowstep MCP file instructions are empty (`null`).
- No backend, authentication, persistence, plan generation, training rules, clinical
  wording, Strava integration, or Karoo integration is included.
- The Continue button emits a local callback for prototype testing only.
- The UI does not yet implement the complete import-first onboarding flow.

Next implementation step after review: connect goal selection to the existing
`goal.schema.json` contract and add the import/review/confirmation steps without putting
prescription logic in onboarding UI code.

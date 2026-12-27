# Synthetic examples

All identifiers, names, measurements, hashes, and reports in these files are synthetic. They are fixtures for schema validation, not real rider, health, Strava, or Karoo data.

- `valid-examples.json` contains valid instances for every contract. The goal fixture contains all four supported variants.
- `invalid-examples.json` contains deliberately invalid instances for every contract.
- The test suite validates both sets and checks that invalid examples fail for their intended rule. Valid fixtures cover all four goals, all four activity sources, pending/confirmed/rejected proposal states, and the active planning-request/scheduling-result examples.
- Standalone active scheduling examples: `planning-request.synthetic-example.json`, `scheduling-result.synthetic-example.json`, and `scheduling-result.ready-for-engine.synthetic-example.json` (schema-only; runtime never produces `ready_for_engine`).

Absent values are represented by omission, not `null`. Timestamps are ISO 8601 UTC values ending in `Z`.

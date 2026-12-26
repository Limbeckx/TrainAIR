# Synthetic examples

All identifiers, names, measurements, hashes, and reports in these files are synthetic. They are fixtures for schema validation, not real rider, health, Strava, or Karoo data.

- `valid-examples.json` contains valid instances for every contract. The goal fixture contains all four supported variants.
- `invalid-examples.json` contains deliberately invalid instances for every contract.
- The test suite validates both sets and checks that invalid examples fail for their intended rule. Valid fixtures cover all four goals, all four activity sources, and pending/confirmed/rejected proposal states.

Absent values are represented by omission, not `null`. Timestamps are ISO 8601 UTC values ending in `Z`.

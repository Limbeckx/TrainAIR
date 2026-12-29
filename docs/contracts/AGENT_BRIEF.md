---
title: Cycling Training App Data Contracts Agent Handoff
version: 0.1.0-draft
date: 2026-12-26
source: Cycling Training App - Requirements v2.0 and User Stories v1.0
---

# Cycling Training App Data Contracts Agent Handoff

This is the supplied historical working brief for drafting TrainAIR's first V1 data contracts. It is retained as source history with a current-scope caveat; the original wording is not independently verified against the DOCX binary or a statement of the current single-owner LAN milestone. The requested result was a reviewable pull request containing schemas and documentation, not a finished application. Current scope and open decisions are governed by `../requirements/Single_Rider_LAN_Supplement.md` and the current story records; original multi-rider and web-and-desktop criteria remain visible as deferred/open scope rather than being silently withdrawn.

## Source documents

- `../requirements/Cycling_Training_App_Requirements_v2.docx` (historical supplied-reference statement:
  version 2.0 working draft dated 26 December 2026; not independently verified against the binary)
- `../user-stories/Cycling_Training_App_User_Stories_v1.md` (supplied user stories;
  its 45 stories are tracked as TrainAIR issues #1–#45)
- This brief, maintained at `docs/contracts/AGENT_BRIEF.md`

## Statuses that must not be relaxed

Preserve the distinction between **confirmed**, **confirmed-with-open-detail**, **working-assumption**, **proposed**, **open**, and **external-validation**. Do not silently turn an open decision into a schema requirement.

Do not invent training thresholds, progression rules, clinical wording, Strava capabilities, Karoo capabilities, authentication providers, database technology, or UI behavior. Report contradictions between source documents instead of resolving them silently. Use synthetic examples only; never put real rider or health data in schemas, tests, logs, or documentation.

Keep onboarding, the deterministic engine, and all other modules behind explicit contract boundaries. Open a pull request for review; do not push directly to `main`.

## Historical contract boundaries

The table below preserves the original brief. It is not the current-milestone decision record. In particular, the original at-least-two-riders and web-and-desktop-first positions remain deferred/open criteria; the current overlay is one authenticated owner on web/LAN, with desktop and multi-rider sequencing undecided.

| Boundary | Position | Contract implication |
|---|---|---|
| Riders | At least two users | Rider-owned records need an ownership boundary. Private isolation is a working assumption, not a confirmed sharing model. |
| Clients | Web and desktop first | Contracts must not depend on a particular UI framework. |
| Goals | Event, raise FTP, get fit, ride farther | Use a discriminated goal union. Do not add “get faster”. |
| Non-event duration | Rider chooses 8 or 12 weeks | Encode `8` or `12` for applicable non-event goals. |
| Age | Adults 18+ only | Represent age eligibility, but leave the minimum age-data field open. |
| Onboarding | Import first, rider confirms | Separate imported data, rider corrections, and final confirmation. |
| Engine | Deterministic; no AI in V1 | Input and output must be structured, repeatable, and independent of UI. |
| Engine files | Separate small set of files with user-editable fields | Define a rule-set envelope and version reference. Editing UI and permissions are deferred. |
| Head unit | Karoo first | Keep canonical workouts independent of Karoo export details. Official capabilities require validation. |
| Activity sync | Attempt last 14 days from Strava on every app open | Represent the request and imported activity; mark Strava as external-validation. |
| Matching | Only previously scheduled, unmatched workouts; rider confirms every match | A candidate match is not a confirmed match. |
| Completion | Matched activity plus explicit completion rules | Separate match confirmation from completion assessment. Rules are open. |
| Fallbacks | Head-unit reading and FIT upload | Use source-specific import metadata inside a shared activity contract. Feasibility requires validation. |
| Feedback | RPE, pain, illness, reschedule | Keep these as distinct report types. |
| Adaptation | Propose changes and wait for rider confirmation | Use pending, confirmed, and rejected proposal states. |
| Security | Recognised baseline to be selected | Include ownership and authorization metadata, but do not claim a completed security design. |
| Stubs | Explicitly stated and documented | Mark placeholder behavior with purpose, limitations, and intended replacement. |

## Contracts

Draft JSON Schema 2020-12 files for:

| Contract | Purpose | Status caution |
|---|---|---|
| `rider.schema.json` | Rider identity and age eligibility | Age-data field and sharing model open |
| `onboarding-submission.schema.json` | Import-first onboarding | Minimum dataset open |
| `goal.schema.json` | Four supported goal variants | Event fields and goal-specific logic proposed/open |
| `engine-input.schema.json` | Deterministic engine input | No UI fields or invented thresholds |
| `engine-output.schema.json` | Deterministic plan and diagnostics | Output schema proposed |
| `training-session.schema.json` | Planned calendar session | Completion statuses open |
| `structured-workout.schema.json` | Device-independent workout instructions | Karoo capabilities external-validation |
| `activity.schema.json` | Imported or manual ride | Strava/head-unit sources external-validation |
| `activity-match.schema.json` | Candidate and confirmed matches | Rider confirmation required; matching rules open |
| `completion-assessment.schema.json` | Result of completion rules | Thresholds and manual overrides open |
| `rider-feedback.schema.json` | RPE, pain, illness, reschedule reports | RPE scale and clinical wording open |
| `plan-change-proposal.schema.json` | Adaptation before rider approval | Pending, confirmed, rejected behavior required |
| `engine-rule-set.schema.json` | Versioned rules envelope | Editing permissions and UI deferred |

Field lists in the original request were starting points, not approval of every field.

## Cross-contract rules

1. Use JSON Schema 2020-12 and declare `x-contract-version: 0.1.0-draft` in each schema.
2. Add `x-status` and `x-open-points` to fields or variants whose requirements are not settled.
3. Include `rider_id` or an explicit equivalent ownership reference on every rider-owned entity. This implements the current working assumption, not a confirmed sharing model.
4. Use field names with explicit units, such as `duration_seconds`, `distance_meters`, `duration_minutes`, and `elevation_meters`.
5. Use ISO 8601 timestamps and state the time-zone convention in the README.
6. Define whether an absent value is represented by omission or `null`. Do not mix the two without documenting it.
7. Use synthetic UUID-like identifiers in examples. Mark the identifier format as proposed until decided.
8. Keep candidate activity matches separate from confirmed matches. Only a confirmed match may be used by a completion assessment.
9. Keep plan-change proposals separate from approved plan versions.
10. Keep canonical workouts separate from Karoo export results and errors.
11. Do not place real credentials, Strava tokens, health answers, or rider data in examples.
12. Document placeholder behavior with purpose, limitations, and intended replacement.

## Repository output

```text
docs/contracts/
  AGENT_BRIEF.md
  README.md
  rider.schema.json
  onboarding-submission.schema.json
  goal.schema.json
  engine-input.schema.json
  engine-output.schema.json
  training-session.schema.json
  structured-workout.schema.json
  activity.schema.json
  activity-match.schema.json
  completion-assessment.schema.json
  rider-feedback.schema.json
  plan-change-proposal.schema.json
  engine-rule-set.schema.json
  examples/
  tests/
```

Review readiness requires:

- Every schema parses as JSON Schema 2020-12.
- Synthetic valid and invalid examples are included.
- Schema validation and contract tests pass.
- README maps each contract to requirement IDs and user-story IDs.
- Four goal variants and the 8-or-12-week constraint are tested.
- Candidate matches require rider confirmation.
- Completion requires a confirmed match and completion-rules reference.
- Plan-change proposals have no approved effect before confirmation.
- Tests cover rider ownership boundaries.
- Determinism is a contract requirement.
- Unresolved items remain visible in `x-open-points` and README.
- No UI, training engine, clinical rules, or real Strava/Karoo integration is implemented.

## Reviewer checklist

Before accepting a pull request, check:

- No open decision has silently become mandatory.
- The four goals and non-goals are unchanged.
- Candidate match, confirmed match, and completion assessment are separate.
- Plan-change proposal and approved plan version are separate.
- Onboarding imported values and rider-confirmed values are distinguishable.
- Engine contracts contain no UI or device-specific fields.
- Workout contracts contain no unverified Karoo assumptions.
- Strava and clinical items remain marked for external validation.
- Examples contain synthetic data only.
- The PR contains contracts and tests, not a disguised application implementation.

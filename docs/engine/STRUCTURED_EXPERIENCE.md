# Structured training experience: canonical values and engine behavior

## Purpose

This document records the exact engine and scheduling behavior for the three
structured-training-experience values. The picklist is not a display-only
label: the value is part of the active `planning-request` **0.4.0** contract and
the `engine-input` **0.2.0-draft** contract, and both the pure deterministic
engine and the application scheduling boundary select the same experience
profile.

All session templates, durations, and power ranges below come from the
explicitly **test-only** complete rule fixture
`docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json`
(version `0.2.0-test`). They are synthetic test mechanics, not approved
training guidance. The production draft remains unresolved and blocked.

## Canonical picklist values

1. `New to structured training`
2. `Some structured rides`
3. `Experienced with structured training`

Any other value is rejected by schema validation, by the engine diagnostics
(`MISSING_STRUCTURED_EXPERIENCE` / `UNSUPPORTED_STRUCTURED_EXPERIENCE`), by
the onboarding adapter, and by the scheduling boundary.

## Exact session-template mapping

Fixture session entries may carry an `experience_levels` array. The shared
selector `trainair_engine.rules.sessions_for_experience(specs, experience)`
selects entries whose list contains the rider’s level. Entries without the
field are legacy/global templates and apply to all levels; the current complete
fixture tags every entry explicitly.

Week 1 examples below use the fixture’s 45-minute duration target for every
session and the fixture power ranges:

| Level | Selected week-1 templates | Session count (week 1) | Default character |
| --- | --- | --- | --- |
| `New to structured training` | 2 × `endurance` (0.56–0.75 FTP), 1 × `long_endurance` (0.56–0.75 FTP). No sweet-spot, threshold, or VO2 max template. | 3 | Most conservative: lowest session count, no threshold/VO2 max work. |
| `Some structured rides` | 1 × `endurance`, 1 × `threshold_development` variant `sweet_spot` (0.88–0.94 FTP), 1 × `vo2_max` (1.06–1.20 FTP), 1 × `long_endurance`. | 4 | Balanced: retains endurance and long-ride basis and adds two structured intensity sessions. |
| `Experienced with structured training` | 1 × `endurance`, 1 × `sweet_spot`, 1 × `threshold_development` variant `threshold` (0.96–1.05 FTP), 1 × `vo2_max`, 1 × `long_endurance`. | 5 | Most demanding when availability allows: adds threshold work while keeping the same 45-minute duration target. |

The pure engine emits sessions/workouts from the selected templates. The
scheduling boundary schedules the selected templates through the existing
availability mechanics. Consequently, identical availability and otherwise
identical inputs produce different engine output (different plan/session IDs,
workout names, purposes, session sets and counts) for the three levels.

## Constraints that are never bypassed

Experience level changes only which of the supported session templates are
requested. It never overrides:

- **Daily availability:** `planning-request.contract_version = "0.4.0"` uses
  `soft_preferences.weekday_targets` in minutes. Positive means the day is
  available and is the soft target; `0` means unavailable and the scheduler
  must not place a session on that day. Unchecked UI days are sent as `0` and
  receive no sessions. Checked days require a positive hours value convertible
  to whole minutes.
- **Long-ride day:** `long_endurance` is placed only on the selected
  `long_ride_day`; an unavailable or blocked long-ride day blocks scheduling.
- **Session cap:** all planned sessions plus start/week-8 assessment
  placeholders must fit `max_sessions_per_week`. The experienced profile can
  therefore be blocked by the cap while a less demanding profile fits.
- **Blocked dates:** inclusive hard date ranges remain in force.
- **Equipment capability:** indoor/outdoor and indoor setup constraints remain
  in force.
- **Rider confirmations:** conflicts and alternatives still require explicit
  rider selection/confirmation; no silent ranking, moving, resizing or
  preselecting occurs. `ready_for_engine` remains gated/unreachable.

## Contract versioning and migration

| Contract / fixture | Version | Change |
| --- | --- | --- |
| `docs/contracts/planning-request.schema.json` | **0.4.0** | Removes `time_zone` (day-level scheduling, no clock-time/hourly placement). 0.3.0 added the required `structured_experience` enum and changed `weekday_targets` semantics (positive = available target, `0` = unavailable/no placement). Old requests are rejected and must be reconfirmed/migrated; no silent migration. |
| `docs/contracts/scheduling-result.schema.json` | **0.2.0** | Removes `time_zone_iana` in alignment with planning-request 0.4.0. |
| `docs/contracts/engine-input.schema.json` | **0.2.0-draft** | Requires `recent_riding.structured_experience` enum; removes `weekly_hours`, `recent_break`, and `other_training`. Legacy fields are rejected. |
| `src/trainair_onboarding.py` | n/a | Removed field names are rejected with `REMOVED_ONBOARDING_FIELDS`; legacy onboarding submissions must be migrated/reconfirmed. Daily availability remains a scheduling-request input. |
| `docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json` | **0.2.0-test** | Adds explicit `experience_levels` tags to session templates; content hash recalculated. |
| `docs/engine/rules/rule-set.schema.json` | **0.2.0-draft** | Documents optional `experience_levels` enum tags on `synthetic_plan` entries and per-level coverage validation. |
| `docs/contracts/onboarding-submission.schema.json` | `0.1.0-draft` (unchanged) | Still an open import/corrections envelope; fixtures, UI, and mapping remove the three legacy fields. |

The active requirements document
(`docs/requirements/Cycling_Training_App_Requirements_v2.docx`, version 2.1)
records the same acceptance criteria and behavior table in section 8.2.

## Implementation and tests

- `src/trainair_engine/rules.py`: canonical level tuple, template selector,
  validation of `experience_levels`, coverage check per level.
- `src/trainair_engine/engine.py`: `_structured_experience` diagnostic checks
  and profile-selected session generation.
- `src/trainair_scheduling.py`: planning-request 0.4.0 validation, selected
  template scheduling, unavailable-day enforcement, and explicit
  `NO_AVAILABLE_DAYS` / `LONG_RIDE_DAY_UNAVAILABLE` conflicts.
- `tests/trainair_engine/test_engine.py`: identical engine input/availability
  with different levels produces different session sets; missing/unknown level
  blocks.
- `tests/trainair_engine/test_scheduling.py`: identical availability with
  different levels produces different scheduling output; unchecked days get no
  sessions; entered daily minutes reach the scheduler; caps still block.
- `tests/trainair_engine/test_local_api.py`: HTTP API carries daily availability
  and structured experience to the scheduler.
- `apps/web/src/OnboardingFlow.test.jsx` and
  `OnboardingFlow.calendar.test.jsx`: seven daily rows, checkbox/hours
  validation and weekly total, picklist values, removed legacy fields, and
  request payload verification.

---
title: Cycling Training App User Stories
version: 1.0
date: 2026-12-26
source: Cycling Training App - Requirements v2.0
story_count: 45
---

# Cycling Training App User Stories

**Version:** 1.0  
**Date:** 26 December 2026  
**Source:** Cycling Training App - Requirements v2.0

## How to use this file

This file contains 45 repo-ready user stories with stable IDs and YAML metadata. Another agent can split them into `docs/user-stories/US-001.md` through `US-045.md`, or convert them into GitHub Issues.

**Status applies to the story scope, not to every acceptance criterion.** All acceptance criteria are draft starting points unless they directly repeat a confirmed decision. They are not approval of a technical design.

- `confirmed`: scope explicitly decided by Eyup.
- `confirmed-with-open-detail`: scope decided, but implementation rules remain open.
- `working-assumption`: used for drafting but still requires confirmation.
- `proposed`: retained from the original document or feedback, not approved.
- `open`: placeholder that is not implementation-ready.
- `validation: required`: official terms, specifications or qualified professional review are required.

Stories marked `open`, `proposed`, `working-assumption` or `validation: required` must not be treated as implementation-ready without resolving their open points.

## Confirmed V1 non-goals

- No AI features in V1.
- Mobile clients are later.
- Head units other than Karoo are later.
- The goal “get faster” is dropped.
- Engine-editing presentation and permissions are deferred.

Original later candidates such as HRV, daily readiness, advanced GPX analysis, strength programming and multiple events are not confirmed V1 scope.

## Story index

| ID | Epic | Story | Release | Status | Validation |
|---|---|---|---|---|---|
| US-001 | Rider access | Create and access a rider profile | V1 | confirmed-with-open-detail | none |
| US-002 | Rider access | Keep rider data isolated | V1 | working-assumption | none |
| US-003 | Rider access | Restrict V1 to adults | V1 | confirmed-with-open-detail | none |
| US-004 | Onboarding | Complete import-first onboarding | V1 | confirmed-with-open-detail | none |
| US-005 | Onboarding | Select a supported goal | V1 | confirmed | none |
| US-006 | Onboarding | Provide event details | V1 | proposed | none |
| US-007 | Onboarding | Choose a non-event plan length | V1 | confirmed | none |
| US-008 | Onboarding | Confirm recent riding history | V1 | proposed | none |
| US-009 | Onboarding | Confirm effort measurement and equipment | V1 | proposed | none |
| US-010 | Onboarding | Confirm training availability | V1 | proposed | none |
| US-011 | Onboarding | Complete safety screening | V1 | proposed | required |
| US-012 | Plan generation | Generate a deterministic training plan | V1 | confirmed-with-open-detail | none |
| US-013 | Plan generation | View the training plan | V1 | confirmed-with-open-detail | none |
| US-014 | Plan generation | Create an event plan | V1 | confirmed-with-open-detail | none |
| US-015 | Plan generation | Create a raise-FTP plan | V1 | confirmed-with-open-detail | none |
| US-016 | Plan generation | Create a get-fit plan | V1 | confirmed-with-open-detail | none |
| US-017 | Plan generation | Create a ride-farther plan | V1 | confirmed-with-open-detail | none |
| US-018 | Plan generation | Explain plan feasibility | V1 | proposed | none |
| US-019 | Workouts | Represent a structured workout | V1 | proposed | none |
| US-020 | Workouts | Send a workout to Karoo | V1 | confirmed-with-open-detail | required |
| US-021 | Workouts | Validate workouts before Karoo export | V1 | proposed | required |
| US-022 | Workouts | Keep Karoo integration replaceable | V1 | proposed | none |
| US-023 | Activity import | Connect a Strava account | V1 | confirmed-with-open-detail | required |
| US-024 | Activity import | Attempt a 14-day Strava sync on app open | V1 | confirmed-with-open-detail | required |
| US-025 | Activity import | Find matches for unmatched scheduled workouts | V1 | confirmed-with-open-detail | none |
| US-026 | Activity import | Confirm every activity match | V1 | confirmed-with-open-detail | none |
| US-027 | Activity import | Use head-unit reading or FIT upload as fallbacks | V1 | confirmed-with-open-detail | required |
| US-028 | Activity import | Handle sync and import failures | V1 | proposed | none |
| US-029 | Activity import | Determine workout completion | V1 | confirmed-with-open-detail | none |
| US-030 | Feedback and adaptation | Add session RPE | V1 | confirmed-with-open-detail | none |
| US-031 | Feedback and adaptation | Report pain | V1 | confirmed-with-open-detail | required |
| US-032 | Feedback and adaptation | Report illness | V1 | confirmed-with-open-detail | none |
| US-033 | Feedback and adaptation | Reschedule training | V1 | confirmed-with-open-detail | none |
| US-034 | Feedback and adaptation | Review proposed plan adaptations | V1 | confirmed-with-open-detail | none |
| US-035 | Feedback and adaptation | Handle missed sessions without stacking | V1 | proposed | none |
| US-036 | Feedback and adaptation | Retain plan history | V1 | proposed | none |
| US-037 | Engine | Store the engine in separate files | V1 | confirmed | none |
| US-038 | Engine | Allow approved users to edit engine fields | Later | confirmed-with-open-detail | none |
| US-039 | Engine | Validate and version engine rule sets | V1 | working-assumption | none |
| US-040 | Engine | Define engine-editing permissions | Later | open | none |
| US-041 | Platform and non-functional | Use the core workflows on web and desktop | V1 | confirmed-with-open-detail | none |
| US-042 | Platform and non-functional | Protect rider data with baseline security controls | V1 | confirmed-with-open-detail | none |
| US-043 | Platform and non-functional | Manage privacy and data requests | V1 | proposed | required |
| US-044 | Platform and non-functional | Register and document development stubs | V1 | confirmed | none |
| US-045 | Platform and non-functional | Enforce modular boundaries | V1 | confirmed-with-open-detail | none |

---

## US-001 - Create and access a rider profile

```yaml
id: US-001
title: Create and access a rider profile
epic: Rider access
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D01, D02]
```

### User story

**As a** rider, **I want** to create and access my own profile on web or desktop, **so that** I can use the training app with my own data.

### Scope

- At least two riders must be supported.
- Web and desktop are the first clients.

### Draft acceptance criteria

- [ ] A rider can create a profile and sign in.
- [ ] A second rider can create a separate profile.
- [ ] The profile is available on the supported web and desktop clients.

### Open points / dependencies

- Registration and authentication methods.
- Profile fields and account-recovery flow.
- Browser and desktop operating-system support matrix.

---

## US-002 - Keep rider data isolated

```yaml
id: US-002
title: Keep rider data isolated
epic: Rider access
release: V1
status: working-assumption
validation: none
requirements: [D01, NFR-SEC-01, O01]
```

### User story

**As a** rider, **I want** my profiles, plans and activities to be visible only to me, **so that** other riders cannot access my personal data.

### Scope

- Private, isolated rider data is the current working assumption, not a confirmed sharing model.

### Draft acceptance criteria

- [ ] A rider cannot read or change another rider’s profile, plan or activities.
- [ ] Imports, exports and engine edits enforce the same ownership boundary.
- [ ] Authorization checks are covered by tests.

### Open points / dependencies

- Whether any shared access or roles are required.
- Ownership rules for shared engine rule sets.

---

## US-003 - Restrict V1 to adults

```yaml
id: US-003
title: Restrict V1 to adults
epic: Rider access
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D13]
```

### User story

**As a** rider, **I want** the app to enforce its 18+ age limit, **so that** the product stays within its confirmed audience.

### Scope

- V1 is for adults aged 18+ only.

### Draft acceptance criteria

- [ ] A rider under 18 cannot create or use a V1 training plan.
- [ ] The rider receives a clear explanation.
- [ ] The minimum data needed to verify age is collected.

### Open points / dependencies

- Whether birth year or a full birth date is required.
- How age is rechecked over time.

---

## US-004 - Complete import-first onboarding

```yaml
id: US-004
title: Complete import-first onboarding
epic: Onboarding
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D14, O02]
```

### User story

**As a** rider, **I want** the app to import available information and let me confirm it, **so that** I do not have to retype data the app already has.

### Scope

- Onboarding follows import first, then rider confirmation.

### Draft acceptance criteria

- [ ] Available information is imported and prefilled.
- [ ] The rider can correct imported answers before plan generation.
- [ ] The rider explicitly confirms the final onboarding data.
- [ ] Missing information is identified clearly.

### Open points / dependencies

- Minimum onboarding dataset.
- Which sources are used for onboarding imports.
- Manual entry when no import is available.
- Final screen count and completion-time target.

---

## US-005 - Select a supported goal

```yaml
id: US-005
title: Select a supported goal
epic: Onboarding
release: V1
status: confirmed
validation: none
requirements: [D03]
```

### User story

**As a** rider, **I want** to choose one of the supported V1 goals, **so that** the app can create the type of plan I need.

### Scope

- The V1 goals are event, raise FTP, get fit and ride farther.
- Get faster is excluded.

### Draft acceptance criteria

- [ ] Only the four confirmed goals are offered.
- [ ] The selected goal is stored with the rider’s onboarding data.
- [ ] Changing goal triggers the agreed plan-review flow.

### Open points / dependencies

- Whether one or multiple goals can be active at once.
- How a goal change affects an existing plan.

---

## US-006 - Provide event details

```yaml
id: US-006
title: Provide event details
epic: Onboarding
release: V1
status: proposed
validation: none
requirements: [D03, Section 7.1]
```

### User story

**As a** rider training for an event, **I want** to provide the event date and demands, **so that** the plan can prepare me for that event.

### Scope

- Original proposed inputs: event date, distance, elevation and ambition.
- Discipline and GPX input are also original proposals, not confirmed V1 scope.

### Draft acceptance criteria

- [ ] Event questions appear only when the event goal is selected.
- [ ] Date, distance, elevation and ambition can be stored.
- [ ] Invalid or incomplete event data is explained.

### Open points / dependencies

- Which event fields are mandatory.
- Whether GPX analysis is included in V1.
- Supported disciplines and ambition levels.

---

## US-007 - Choose a non-event plan length

```yaml
id: US-007
title: Choose a non-event plan length
epic: Onboarding
release: V1
status: confirmed
validation: none
requirements: [D12]
```

### User story

**As a** rider, **I want** to choose an 8-week or 12-week plan for a non-event goal, **so that** the plan fits the period I want to train.

### Scope

- Riders choose 8 or 12 weeks for non-event goals.

### Draft acceptance criteria

- [ ] The choice is offered for raise FTP, get fit and ride farther.
- [ ] Only 8 or 12 weeks can be selected.
- [ ] The selected duration determines the plan end date.

### Open points / dependencies

- How event-plan length is calculated.
- Whether the rider can extend or shorten a plan later.

---

## US-008 - Confirm recent riding history

```yaml
id: US-008
title: Confirm recent riding history
epic: Onboarding
release: V1
status: proposed
validation: none
requirements: [Section 7.2, O02]
```

### User story

**As a** rider, **I want** to confirm my recent riding history, **so that** the plan starts from my actual training rather than a generic level.

### Scope

- Active follow-up inputs are seven Monday–Sunday daily-availability rows, each with an availability checkbox and hours input; unchecked days are unavailable and checked days require a valid positive hours value. The displayed weekly total is the sum of checked daily hours.
- Structured training experience is a required picklist: `New to structured training`, `Some structured rides`, `Experienced with structured training`; it changes actual engine/scheduling session-template selection (`New` = 3 week-1 templates, `Some` = 4, `Experienced` = 5 in the complete test-only fixture; see `docs/engine/STRUCTURED_EXPERIENCE.md`).
- Recent break and Other training were removed from the UI, submitted data, validation, fixtures, and active documentation. Legacy `weekly_hours`, `recent_break`, and `other_training` fields are rejected by migration.

### Draft acceptance criteria

- [ ] Imported values can be reviewed and corrected.
- [ ] Each Monday–Sunday row has an availability checkbox and hours input; unchecked days are unavailable and receive no sessions.
- [ ] Checked days require a valid positive hours value; invalid values are rejected and the weekly total is shown.
- [ ] Entered daily hours pass through the API into the scheduling engine.
- [ ] Structured training experience offers the three defined picklist values and changes engine output for otherwise identical input.
- [ ] Missing history is handled without blocking the rider unnecessarily.

### Open points / dependencies

- Minimum required fields.
- How variable weeks and recent intensity are represented.
- Whether session RPE history is required.

---

## US-009 - Confirm effort measurement and equipment

```yaml
id: US-009
title: Confirm effort measurement and equipment
epic: Onboarding
release: V1
status: proposed
validation: none
requirements: [Section 7.3]
```

### User story

**As a** rider, **I want** to tell the app which sensors, trainer and fitness metrics I have, **so that** workouts use targets I can actually follow.

### Scope

- Original proposed inputs cover outdoor sensors, indoor setup, FTP, heart rate, weight and terrain.

### Draft acceptance criteria

- [ ] The rider can select power, heart rate, cadence or no sensor.
- [ ] Indoor setup can be recorded.
- [ ] Unknown FTP or heart rate can be recorded as unknown.

### Open points / dependencies

- Minimum required equipment data.
- Fallback zones and week-1 test behavior.
- Whether weight and terrain are used in V1.

---

## US-010 - Confirm training availability

```yaml
id: US-010
title: Confirm training availability
epic: Onboarding
release: V1
status: proposed
validation: none
requirements: [Section 7.4]
```

### User story

**As a** rider, **I want** to confirm when and how long I can train, **so that** sessions fit around my real schedule.

### Scope

- Original proposed inputs cover time per day, long-ride day, maximum sessions, indoor or outdoor preference, fixed rides and blocked dates.

### Draft acceptance criteria

- [ ] Availability can be entered for each day.
- [ ] A preferred long-ride day can be selected.
- [ ] Fixed commitments and blocked dates can be recorded.

### Open points / dependencies

- Hard versus soft constraints.
- Preferred days versus available days.
- Minimum session duration and conflict priority.

---

## US-011 - Complete safety screening

```yaml
id: US-011
title: Complete safety screening
epic: Onboarding
release: V1
status: proposed
validation: required
requirements: [Section 7.5, O12]
```

### User story

**As a** rider, **I want** to complete a clear safety screening, **so that** the plan respects restrictions that affect safe participation.

### Scope

- Original screening questions are retained only as proposals.
- Qualified sports-medicine review is required before release to other riders.

### Draft acceptance criteria

- [ ] Screening wording has documented professional approval.
- [ ] The outcome produces explicit allowed, modified or blocked behavior.
- [ ] The rider receives clear next-step information.
- [ ] Only necessary screening data is retained.

### Open points / dependencies

- Final clinical wording and urgency escalation.
- Screening outcome names and storage.
- Review and expiry of screening answers.

---

## US-012 - Generate a deterministic training plan

```yaml
id: US-012
title: Generate a deterministic training plan
epic: Plan generation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D05, D06, NFR-MOD-01]
```

### User story

**As a** rider, **I want** the app to generate my plan using deterministic rules, **so that** the prescription is explainable, repeatable and testable.

### Scope

- No AI features are used in V1.
- The engine is separate from onboarding and other modules.

### Draft acceptance criteria

- [ ] The same rider data and rule-set version produce the same plan.
- [ ] Plan generation uses the validated engine interface.
- [ ] Onboarding and UI code do not contain independent prescription rules.
- [ ] Engine output passes constraint validation.

### Open points / dependencies

- Detailed progression, intensity and recovery rules.
- Engine input and output schemas.
- Rule-set versioning format.

---

## US-013 - View the training plan

```yaml
id: US-013
title: View the training plan
epic: Plan generation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D04]
```

### User story

**As a** rider, **I want** to view my training plan on web or desktop, **so that** I can see what I am expected to do.

### Scope

- Viewing the plan is an essential V1 workflow.

### Draft acceptance criteria

- [ ] Planned sessions are visible in a calendar or equivalent plan view.
- [ ] Each session shows its date and basic prescription.
- [ ] Session status is visible.
- [ ] The view uses the current approved plan version.

### Open points / dependencies

- Calendar layout and filters.
- Exact session fields and intensity display.
- How plan versions are presented.

---

## US-014 - Create an event plan

```yaml
id: US-014
title: Create an event plan
epic: Plan generation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D03, Section 6]
```

### User story

**As a** rider, **I want** to create a plan for my event, **so that** I can prepare for its date and demands.

### Scope

- Event is a confirmed V1 goal.
- Detailed event-planning logic is not yet approved.

### Draft acceptance criteria

- [ ] The plan uses the confirmed event data.
- [ ] The plan ends in time for the event.
- [ ] Event feasibility is evaluated.
- [ ] The engine applies the approved event rules.

### Open points / dependencies

- Build-up and taper rules.
- Distance and elevation thresholds.
- Ambition levels and feasibility communication.

---

## US-015 - Create a raise-FTP plan

```yaml
id: US-015
title: Create a raise-FTP plan
epic: Plan generation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D03, Section 6]
```

### User story

**As a** rider, **I want** to create a plan aimed at raising my FTP, **so that** I can work toward a higher functional threshold power.

### Scope

- Raise FTP is a confirmed V1 goal.
- FTP means Functional Threshold Power, measured in watts.

### Draft acceptance criteria

- [ ] The plan uses the approved threshold-development rules.
- [ ] FTP source, method and date are stored when available.
- [ ] Unknown FTP follows the approved fallback.
- [ ] Completing workouts alone does not automatically raise FTP.

### Open points / dependencies

- Testing and estimation method.
- Threshold zones and progression.
- Reassessment timing and FTP history behavior.

---

## US-016 - Create a get-fit plan

```yaml
id: US-016
title: Create a get-fit plan
epic: Plan generation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D03, O03]
```

### User story

**As a** rider, **I want** to create a general fitness plan, **so that** I can improve my overall cycling fitness.

### Scope

- Get fit is a confirmed V1 goal.

### Draft acceptance criteria

- [ ] The plan follows approved general-fitness rules.
- [ ] Its behavior is distinguishable from raise FTP and ride farther, or the goals are consciously merged.
- [ ] The rider can understand the plan’s purpose.

### Open points / dependencies

- Definition of general fitness.
- Distinct intensity and progression logic.
- Whether this goal should remain separate.

---

## US-017 - Create a ride-farther plan

```yaml
id: US-017
title: Create a ride-farther plan
epic: Plan generation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D03, O03]
```

### User story

**As a** rider, **I want** to create a plan that builds my long-ride endurance, **so that** I can ride farther over time.

### Scope

- Ride farther is a confirmed V1 goal.

### Draft acceptance criteria

- [ ] The plan includes an approved long-ride progression.
- [ ] Starting point uses confirmed recent-riding data.
- [ ] Availability limits are respected.
- [ ] Unrealistic targets produce a feasibility warning.

### Open points / dependencies

- Long-ride progression limits.
- Recovery-week placement.
- Target-distance input and feasibility thresholds.

---

## US-018 - Explain plan feasibility

```yaml
id: US-018
title: Explain plan feasibility
epic: Plan generation
release: V1
status: proposed
validation: none
requirements: [Section 8, O03]
```

### User story

**As a** rider, **I want** to know when my goal and available time do not match, **so that** I can adjust my goal or schedule instead of following an unrealistic plan.

### Scope

- Original proposal: warn when the longest ride is far short of the event and time is tight.

### Draft acceptance criteria

- [ ] Feasibility problems are explained in plain language.
- [ ] The app suggests approved alternatives.
- [ ] Uncertainty is visible rather than hidden.

### Open points / dependencies

- Feasibility thresholds.
- Available alternatives.
- Whether generation is blocked or only warned.

---

## US-019 - Represent a structured workout

```yaml
id: US-019
title: Represent a structured workout
epic: Workouts
release: V1
status: proposed
validation: none
requirements: [Section 9, NFR-MOD-01]
```

### User story

**As a** rider, **I want** my session to have a clear structured workout, **so that** I know the warm-up, intervals, recoveries and cool-down.

### Scope

- A device-independent workout representation is proposed.
- Training session, structured workout and completed activity remain separate concepts.

### Draft acceptance criteria

- [ ] A workout contains ordered steps.
- [ ] Steps support duration and explicit targets.
- [ ] Warm-up, interval, recovery and cool-down steps can be represented.
- [ ] A session can reference a structured workout.

### Open points / dependencies

- Canonical schema and supported target types.
- Distance-based steps.
- RPE and cadence fallback representation.

---

## US-020 - Send a workout to Karoo

```yaml
id: US-020
title: Send a workout to Karoo
epic: Workouts
release: V1
status: confirmed-with-open-detail
validation: required
requirements: [D04, D07, O08]
```

### User story

**As a** rider, **I want** to send a planned workout to my Karoo, **so that** I can follow it on my head unit.

### Scope

- Sending workouts to the head unit is essential V1 scope.
- Karoo is the first target.

### Draft acceptance criteria

- [ ] Official Karoo capabilities are documented before implementation.
- [ ] A supported workout can be exported through the agreed transfer workflow.
- [ ] Success and failure are visible to the rider.
- [ ] The exported workout preserves approved targets.

### Open points / dependencies

- Karoo models and FIT/ZWO capabilities.
- File-transfer mechanism.
- Supported targets and conversion rules.

---

## US-021 - Validate workouts before Karoo export

```yaml
id: US-021
title: Validate workouts before Karoo export
epic: Workouts
release: V1
status: proposed
validation: required
requirements: [Section 9.1, O08]
```

### User story

**As a** rider, **I want** the app to check whether my workout can be exported correctly, **so that** targets are not silently lost or changed.

### Scope

- Original Karoo constraints are retained only for official verification.

### Draft acceptance criteria

- [ ] Unsupported steps or targets are identified before export.
- [ ] The rider receives an actionable error or approved alternative.
- [ ] Export validation is covered by adapter tests.
- [ ] No unsupported target is silently dropped.

### Open points / dependencies

- Absolute versus relative targets.
- Heart-rate and cadence fallback behavior.
- Distance-step conversion.

---

## US-022 - Keep Karoo integration replaceable

```yaml
id: US-022
title: Keep Karoo integration replaceable
epic: Workouts
release: V1
status: proposed
validation: none
requirements: [NFR-MOD-01, Section 10]
```

### User story

**As a** maintainer, **I want** Karoo export to sit behind a device-independent interface, **so that** another head-unit adapter can be added without rewriting the engine.

### Scope

- Other head units are later, but modular separation is a confirmed principle.

### Draft acceptance criteria

- [ ] The engine has no Karoo-specific export dependency.
- [ ] The adapter implements a documented workout-export contract.
- [ ] Adapter behavior has contract tests.
- [ ] A second adapter can be added without changing prescription logic.

### Open points / dependencies

- Adapter interface and error model.
- Capability-discovery format.

---

## US-023 - Connect a Strava account

```yaml
id: US-023
title: Connect a Strava account
epic: Activity import
release: V1
status: confirmed-with-open-detail
validation: required
requirements: [D08, O06]
```

### User story

**As a** rider, **I want** to connect my Strava account, **so that** the app can request my recent activities.

### Scope

- Strava use is a working assumption, not confirmed permission.

### Draft acceptance criteria

- [ ] Current Strava terms are reviewed and approved before implementation.
- [ ] The rider authenticates and sees what data is collected and why.
- [ ] Consent withdrawal and deletion are supported.
- [ ] Only the rider’s own data is displayed.

### Open points / dependencies

- Access tier and subscription requirements.
- Scopes, caching, retention and rate limits.
- Attribution and support information.

---

## US-024 - Attempt a 14-day Strava sync on app open

```yaml
id: US-024
title: Attempt a 14-day Strava sync on app open
epic: Activity import
release: V1
status: confirmed-with-open-detail
validation: required
requirements: [D08]
```

### User story

**As a** rider, **I want** the app to attempt to read my last 14 days of Strava activities whenever it opens, **so that** recent rides can be matched without a separate import step.

### Scope

- The requested trigger is every app open.
- The window is the last 14 days.
- Strava remains provisional pending validation.

### Draft acceptance criteria

- [ ] Each app open triggers an attempted sync for the signed-in rider.
- [ ] Only activities from the requested window are considered.
- [ ] Repeated opens do not create duplicate activities.
- [ ] Sync behavior complies with approved rate-limit and caching rules.

### Open points / dependencies

- Whether sync blocks app use.
- Retry and offline behavior.
- Time-zone and activity-date handling.

---

## US-025 - Find matches for unmatched scheduled workouts

```yaml
id: US-025
title: Find matches for unmatched scheduled workouts
epic: Activity import
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D08, O05]
```

### User story

**As a** rider, **I want** the app to suggest matches only for scheduled workouts that are not already matched, **so that** existing matches are not overwritten.

### Scope

- Only previously scheduled, not-yet-matched workouts are eligible.

### Draft acceptance criteria

- [ ] Already matched workouts are excluded from new candidates.
- [ ] Only activities belonging to the signed-in rider are considered.
- [ ] Possible matches are presented as suggestions, not confirmed facts.
- [ ] Ambiguous candidates are identifiable.

### Open points / dependencies

- Date, duration, distance and activity-type matching rules.
- One-to-one versus one-to-many matching.
- Ambiguity threshold.

---

## US-026 - Confirm every activity match

```yaml
id: US-026
title: Confirm every activity match
epic: Activity import
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D09, O05]
```

### User story

**As a** rider, **I want** to review and confirm every suggested activity match, **so that** the app does not attach a ride to the wrong workout.

### Scope

- Every match requires rider confirmation.

### Draft acceptance criteria

- [ ] A suggested match has no confirmed effect before rider approval.
- [ ] The rider can confirm or reject a suggestion.
- [ ] The confirmed activity and workout are linked.
- [ ] The rider can see the resulting match status.

### Open points / dependencies

- Manual unmatch and rematch.
- Whether rejected suggestions can be reconsidered.
- Confirmation batching.

---

## US-027 - Use head-unit reading or FIT upload as fallbacks

```yaml
id: US-027
title: Use head-unit reading or FIT upload as fallbacks
epic: Activity import
release: V1
status: confirmed-with-open-detail
validation: required
requirements: [D15, O07]
```

### User story

**As a** rider, **I want** to read activities from my head unit or upload FIT files, **so that** I can still import rides when Strava is unavailable.

### Scope

- Head-unit reading and FIT upload are confirmed fallback scope.

### Draft acceptance criteria

- [ ] Supported head-unit or FIT data can be imported through the agreed workflow.
- [ ] Invalid files produce a clear error.
- [ ] Imported activities enter the same rider-confirmation matching flow.
- [ ] Duplicate imports are handled.

### Open points / dependencies

- Supported Karoo reading mechanism and file formats.
- FIT parser and validation rules.
- Duplicate detection and manual activity entry.

---

## US-028 - Handle sync and import failures

```yaml
id: US-028
title: Handle sync and import failures
epic: Activity import
release: V1
status: proposed
validation: none
requirements: [Section 4.2]
```

### User story

**As a** rider, **I want** clear feedback when an activity sync or import fails, **so that** I know what happened and what I can do next.

### Scope

- Detailed failure behavior was not confirmed.

### Draft acceptance criteria

- [ ] Failures are visible without exposing credentials or sensitive data.
- [ ] The rider can retry or use an approved fallback.
- [ ] A failed attempt does not create duplicate matches.
- [ ] The rest of the app remains usable where possible.

### Open points / dependencies

- Retry policy, offline behavior and error messages.
- Whether app opening waits for sync.

---

## US-029 - Determine workout completion

```yaml
id: US-029
title: Determine workout completion
epic: Activity import
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D10, O04]
```

### User story

**As a** rider, **I want** completion to use my confirmed activity and explicit rules, **so that** a matched ride is not automatically treated as a fully completed workout.

### Scope

- Completion requires a matched activity plus explicit completion rules.

### Draft acceptance criteria

- [ ] A match alone does not define full completion.
- [ ] Approved rules determine completed or partially completed status.
- [ ] Skipped and manually recorded sessions have explicit statuses.
- [ ] The rider can see the resulting status.

### Open points / dependencies

- Duration, intensity and interval-completion thresholds.
- Manual override and skipped-session behavior.
- Treatment of unmatched activities.

---

## US-030 - Add session RPE

```yaml
id: US-030
title: Add session RPE
epic: Feedback and adaptation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D04, Section 8.1]
```

### User story

**As a** rider, **I want** to add my rating of perceived exertion after a ride, **so that** the app can consider how hard the session felt.

### Scope

- Adding RPE is an essential V1 workflow.
- Using duration × RPE as a load metric is only a proposal.

### Draft acceptance criteria

- [ ] The rider can enter RPE for a ride.
- [ ] The value is stored with the relevant activity or session.
- [ ] The rider can see the recorded value.
- [ ] Any load calculation follows the approved scale and formula.

### Open points / dependencies

- RPE scale and collection timing.
- Editing behavior.
- Whether and how RPE affects progression.

---

## US-031 - Report pain

```yaml
id: US-031
title: Report pain
epic: Feedback and adaptation
release: V1
status: confirmed-with-open-detail
validation: required
requirements: [D04, D11, O12]
```

### User story

**As a** rider, **I want** to report pain separately from normal effort, **so that** the app can respond conservatively instead of treating pain as ordinary fatigue.

### Scope

- Reporting pain is essential V1 scope.
- Clinical wording and escalation require qualified review.

### Draft acceptance criteria

- [ ] Pain is distinct from RPE and general soreness.
- [ ] A report leads to the approved safety workflow.
- [ ] Any plan change is proposed and confirmed by the rider.
- [ ] Concerning symptoms follow approved escalation wording.

### Open points / dependencies

- Pain follow-up questions and retention.
- Persistent or worsening pain rules.
- Professional-support and urgency wording.

---

## US-032 - Report illness

```yaml
id: US-032
title: Report illness
epic: Feedback and adaptation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D04, D11]
```

### User story

**As a** rider, **I want** to tell the app that I am ill, **so that** the plan can be adapted instead of expecting normal training.

### Scope

- Reporting illness is an essential V1 workflow.
- Changes are proposed and require rider confirmation.

### Draft acceptance criteria

- [ ] The rider can report illness.
- [ ] The app proposes an approved plan change.
- [ ] The rider can confirm or reject the proposal.
- [ ] The return-to-training approach is visible.

### Open points / dependencies

- Illness duration input.
- Return-to-training ramp.
- When professional advice is recommended.

---

## US-033 - Reschedule training

```yaml
id: US-033
title: Reschedule training
epic: Feedback and adaptation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D04, D11]
```

### User story

**As a** rider, **I want** to reschedule my training when my availability changes, **so that** the plan can reflect my current schedule.

### Scope

- Rescheduling is an essential V1 workflow.
- Plan changes are proposed and confirmed.

### Draft acceptance criteria

- [ ] The rider can change availability or request a reschedule.
- [ ] The app shows the proposed affected sessions.
- [ ] The rider confirms before the plan changes.
- [ ] Confirmed completed activities remain intact.

### Open points / dependencies

- Local reschedule versus full regeneration.
- Constraint priority.
- How far ahead changes may reach.

---

## US-034 - Review proposed plan adaptations

```yaml
id: US-034
title: Review proposed plan adaptations
epic: Feedback and adaptation
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D11]
```

### User story

**As a** rider, **I want** to review and confirm plan changes after illness, pain or missed rides, **so that** I stay in control of changes to my plan.

### Scope

- Proposal followed by rider confirmation is confirmed for illness, pain and missed rides.

### Draft acceptance criteria

- [ ] The app explains which sessions would change.
- [ ] The rider can confirm or reject the proposal.
- [ ] No proposed change is applied before confirmation.
- [ ] The reason for the proposal is visible.

### Open points / dependencies

- Safety restrictions that may require automatic blocking.
- Explanation format.
- Plan-version history presentation.

---

## US-035 - Handle missed sessions without stacking

```yaml
id: US-035
title: Handle missed sessions without stacking
epic: Feedback and adaptation
release: V1
status: proposed
validation: none
requirements: [Section 8]
```

### User story

**As a** rider, **I want** missed sessions to be handled without simply piling them onto later days, **so that** my plan does not become an unrealistic catch-up schedule.

### Scope

- Never stacking missed sessions is an original proposed rule, not a confirmed requirement.

### Draft acceptance criteria

- [ ] A missed session is not automatically added to a later day.
- [ ] The adaptation follows approved missed-session rules.
- [ ] The rider reviews any proposed change.

### Open points / dependencies

- Missed-session and missed-week rules.
- Interaction with event feasibility.
- When a plan is regenerated.

---

## US-036 - Retain plan history

```yaml
id: US-036
title: Retain plan history
epic: Feedback and adaptation
release: V1
status: proposed
validation: none
requirements: [Section 8.1, Section 12]
```

### User story

**As a** rider, **I want** to see previous plan versions and why they changed, **so that** I can understand how my plan evolved.

### Scope

- Plan versioning is proposed from product feedback.

### Draft acceptance criteria

- [ ] Previous approved versions are retained.
- [ ] Change date, reason and rule-set version are recorded.
- [ ] Completed activity history is not overwritten.

### Open points / dependencies

- Retention period.
- User-facing history design.
- Audit detail and sensitive-data minimization.

---

## US-037 - Store the engine in separate files

```yaml
id: US-037
title: Store the engine in separate files
epic: Engine
release: V1
status: confirmed
validation: none
requirements: [D06, NFR-ENG-01]
```

### User story

**As a** maintainer, **I want** the deterministic engine to be stored separately in a small number of files, **so that** its rules can be reviewed and changed independently of the app.

### Scope

- Separate engine files and user-editable fields are confirmed.
- The exact number and format of files are not specified.

### Draft acceptance criteria

- [ ] Engine rules are not embedded throughout onboarding or UI code.
- [ ] The engine has an explicit boundary and interface.
- [ ] Rule files have a documented format.
- [ ] The application loads rules through the engine module.

### Open points / dependencies

- File count, formats and directory structure.
- Rule schema and loading mechanism.

---

## US-038 - Allow approved users to edit engine fields

```yaml
id: US-038
title: Allow approved users to edit engine fields
epic: Engine
release: Later
status: confirmed-with-open-detail
validation: none
requirements: [D06, O09]
```

### User story

**As a** rules editor, **I want** to alter permitted engine fields through an approved interface, **so that** the engine can be tuned without changing application code.

### Scope

- User-editable fields are confirmed.
- Presentation and change workflow are explicitly deferred.

### Draft acceptance criteria

- [ ] Only permitted fields can be edited.
- [ ] Edits use the validated engine interface.
- [ ] Invalid edits are rejected with useful feedback.
- [ ] The affected rule-set version is identifiable.

### Open points / dependencies

- Editing UI, roles and approval flow.
- Per-rider versus shared rule sets.
- Effect on existing plans.

---

## US-039 - Validate and version engine rule sets

```yaml
id: US-039
title: Validate and version engine rule sets
epic: Engine
release: V1
status: working-assumption
validation: none
requirements: [NFR-ENG-01, O09]
```

### User story

**As a** maintainer, **I want** rule sets to be validated and versioned before use, **so that** an edit cannot silently produce an invalid or untraceable plan.

### Scope

- Versioned, validated rule sets are a working assumption made during requirements discussion.

### Draft acceptance criteria

- [ ] Invalid rule sets are rejected before plan generation.
- [ ] Every generated plan records its rule-set version.
- [ ] A previous valid version can be identified.
- [ ] Validation tests cover safety and scheduling constraints.

### Open points / dependencies

- Schema, version format, rollback and audit requirements.
- Approval required before a new version becomes active.

---

## US-040 - Define engine-editing permissions

```yaml
id: US-040
title: Define engine-editing permissions
epic: Engine
release: Later
status: open
validation: none
requirements: [O09]
```

### User story

**As a** rules editor, **I want** clear permissions for changing engine rules, **so that** users cannot accidentally or maliciously change restrictions beyond their authority.

### Scope

- This story is a placeholder because permissions were explicitly deferred.

### Draft acceptance criteria

- [ ] Roles and editable field groups are documented.
- [ ] Safety-critical fields have explicit controls.
- [ ] Authorization is enforced by the engine boundary, not only the UI.
- [ ] Changes are auditable.

### Open points / dependencies

- All permission, approval, sharing and safety-critical editing decisions.
- Whether this story belongs in V1 at all.

---

## US-041 - Use the core workflows on web and desktop

```yaml
id: US-041
title: Use the core workflows on web and desktop
epic: Platform and non-functional
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D02, D04]
```

### User story

**As a** rider, **I want** to use the core V1 workflows on web and desktop, **so that** I can create, view and manage my plan on the supported clients.

### Scope

- Web and desktop are first.
- Mobile is later.

### Draft acceptance criteria

- [ ] Confirmed V1 workflows are available on both target clients.
- [ ] Rider authorization is enforced consistently.
- [ ] Device export and activity import use the same module contracts.
- [ ] Supported platforms are documented.

### Open points / dependencies

- Web browser matrix.
- Desktop packaging and operating systems.
- Whether offline behavior is required.

---

## US-042 - Protect rider data with baseline security controls

```yaml
id: US-042
title: Protect rider data with baseline security controls
epic: Platform and non-functional
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [NFR-SEC-01, O10]
```

### User story

**As a** rider, **I want** the app to follow recognised security practices, **so that** my personal and health-related data is protected.

### Scope

- Security by design is requested.
- A recognised baseline must be selected during detailed requirements.

### Draft acceptance criteria

- [ ] A recognised security baseline is selected and documented.
- [ ] Per-rider authorization, least privilege and data isolation are implemented.
- [ ] Data is encrypted in transit and at rest.
- [ ] Secrets are kept outside source control.
- [ ] Controls have verification tests.

### Open points / dependencies

- Baseline and assurance level.
- Threat model, logging, retention and incident response.
- Security review cadence.

---

## US-043 - Manage privacy and data requests

```yaml
id: US-043
title: Manage privacy and data requests
epic: Platform and non-functional
release: V1
status: proposed
validation: required
requirements: [Section 11, O13]
```

### User story

**As a** rider, **I want** to control my data and request export or deletion, **so that** I can exercise my privacy choices.

### Scope

- Original privacy proposals require legal and detailed review.

### Draft acceptance criteria

- [ ] Consent and withdrawal flows are documented.
- [ ] Riders can request access, correction, export and deletion.
- [ ] Deletion completion can be confirmed.
- [ ] Retention and third-party data handling are documented.

### Open points / dependencies

- GDPR Article 9 analysis.
- Retention periods and deletion scope.
- Strava-specific deletion and display obligations.

---

## US-044 - Register and document development stubs

```yaml
id: US-044
title: Register and document development stubs
epic: Platform and non-functional
release: V1
status: confirmed
validation: none
requirements: [NFR-STUB-01, O11]
```

### User story

**As a** maintainer, **I want** every development stub to be explicitly registered and documented, **so that** temporary implementations are not mistaken for completed functionality.

### Scope

- Stubs are allowed only when explicitly stated and documented.

### Draft acceptance criteria

- [ ] Every stub has a register entry with purpose, location, limitations and intended replacement.
- [ ] No undocumented stubs are present.
- [ ] User-facing limitations are disclosed.
- [ ] Stubs are reviewed before release.

### Open points / dependencies

- Register location and format.
- Ownership, review cadence and removal criteria.

---

## US-045 - Enforce modular boundaries

```yaml
id: US-045
title: Enforce modular boundaries
epic: Platform and non-functional
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [NFR-MOD-01]
```

### User story

**As a** maintainer, **I want** onboarding, engine and other modules to remain neatly separated, **so that** components can be tested and changed without unintended coupling.

### Scope

- Clear separation is required throughout the app.

### Draft acceptance criteria

- [ ] Onboarding contains no prescription logic.
- [ ] The engine does not own UI or device integrations.
- [ ] Modules communicate through explicit interfaces.
- [ ] Modules have independent tests and boundary contract tests.
- [ ] Allowed dependency directions are documented.

### Open points / dependencies

- Concrete module map and interface contracts.
- Package and repository structure.

---

## Recommended repository layout

```text
docs/
  requirements/
    Cycling_Training_App_Requirements_v2.docx
  user-stories/
    README.md
    US-001.md
    US-002.md
    ...
    US-045.md
```

Each story file should retain its ID, metadata, requirement references, draft acceptance criteria and open points. Do not remove the status labels when converting stories into GitHub Issues.

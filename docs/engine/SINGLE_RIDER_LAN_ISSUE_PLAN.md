# Single-rider LAN issue-mutation plan

**Status:** detailed plan only; **not an exact executable mutation script**. No issue, label, issue type, comment, or issue state was changed by this documentation PR.

**Baseline:** TrainAIR `main` at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, checked 2026-12-29.

**Related scope:** `../requirements/Single_Rider_LAN_Supplement.md`.

## 1. Why this is a plan, not an exact mutation script

- Complete proposed replacement bodies for every proposed body replacement and complete proposed bodies for all ten new issues appear below. Exact append text and exact comment text also appear below.
- The executing agent must re-read every target immediately before mutation. The bodies below are based on the 2026-12-29 snapshot; later comments or edits can make blind replacement unsafe.
- Proposed labels `P0`, `P1`, `Later`, `security`, `deployment`, and `acceptance` **do not exist** in the repository label list checked on 2026-12-29 and require creation. Existing label `documentation` exists.
- Issue types `Task` and `Feature` **exist and are enabled** in `GET /repos/Limbeckx/TrainAIR/issue-types`, checked 2026-12-29. Their IDs were `368539030` and `368539032` respectively at that check; re-read them before use rather than relying on these IDs.
- New-issue numbers below are plan-local identifiers, not GitHub issue numbers. Links to them must be filled after creation.
- KarooMCP proposals are included as exact draft comments, but repository, current head, and issue state must be re-verified before any mutation.
- Require Eyup’s explicit approval for label/type creation and each mutation batch. Do not infer approval from this document.

## 2. Mutation rules

- Delete no issues. Do not close or reopen anything during this documentation PR.
- Preserve #20 for live Karoo acceptance and approved production targets, #21 for Eyup acceptance, and #22 for second-adapter proof and live acceptance.
- Update an existing user-story issue from its corresponding individual story file rather than creating a duplicate story issue.
- For body replacements below, replace the **entire issue body** with the exact fenced text, preserving the issue title and state. Do not append a second copy.
- For appended notes below, append the exact fenced block **after the final existing body line**, separated by one blank line. Do not replace or reorder existing body content.
- For comments below, create exactly one new issue comment containing only the exact fenced text. Do not edit or delete earlier comments. For #29/#30, create the actual N8 issue first if approved, then add a second comment containing only its actual GitHub issue URL.
- “No change” rows require no mutation. The two explicit label-only rows for #38/#40 require separate approval and no other mutation.

## 3. Existing TrainAIR issues: exact operations

| Issue | Current title | Operation | Exact labels to add | Exact issue type |
|---|---|---|---|---|
| #1 | [US-001] Create and access a rider profile | Replace entire body with B-001 in section 4 | `P0`, `security` | Preserve current type |
| #2 | [US-002] Keep rider data isolated | Replace entire body with B-002 in section 4 | `P0`, `security` | Preserve current type |
| #3 | [US-003] Restrict V1 to adults | No change in this batch | None | Preserve current type |
| #4 | [US-004] Complete import-first onboarding | Replace entire body with B-004 in section 4 | `P0` | Preserve current type |
| #5 | [US-005] Select a supported goal | Append note N-005 in section 4 | None | Preserve current type |
| #6 | [US-006] Provide event details | No change in this batch | None | Preserve current type |
| #7 | [US-007] Choose a non-event plan length | Append note N-007 in section 4 | None | Preserve current type |
| #8 | [US-008] Confirm recent riding history | No change in this batch | None | Preserve current type |
| #9 | [US-009] Confirm effort measurement and equipment | No change in this batch | None | Preserve current type |
| #10 | [US-010] Confirm training availability | No change in this batch | None | Preserve current type |
| #11 | [US-011] Complete safety screening | Replace entire body with B-011 in section 4 | `P0`, `acceptance` | Preserve current type |
| #12 | [US-012] Generate a deterministic training plan | No change in this batch | None | Preserve current type |
| #13 | [US-013] View the training plan | No change in this batch | None | Preserve current type |
| #14 | [US-014] Create an event plan | Append note N-014 in section 4 | None | Preserve current type |
| #15 | [US-015] Create a raise-FTP plan | No change in this batch | None | Preserve current type |
| #16 | [US-016] Create a get-fit plan | Append note N-016 in section 4 | None | Preserve current type |
| #17 | [US-017] Create a ride-farther plan | Append note N-017 in section 4 | None | Preserve current type |
| #18 | [US-018] Explain plan feasibility | No change in this batch | None | Preserve current type |
| #19 | [US-019] Represent a structured workout | Replace entire body with B-019 in section 4 | None | Preserve current type |
| #20 | [US-020] Send a workout to Karoo | Replace entire body with B-020 in section 4; add exact comment C-020 in section 5 | `acceptance` | Preserve current type |
| #21 | [US-021] Validate workouts before Karoo export | Replace entire body with B-021 in section 4; add exact comment C-021 in section 5 | None | Preserve current type |
| #22 | [US-022] Keep Karoo integration replaceable | Replace entire body with B-022 in section 4; add exact comment C-022 in section 5 | None | Preserve current type |
| #23 | [US-023] Connect a Strava account | Replace entire body with B-023 in section 4 | None | Preserve current type |
| #24 | [US-024] Attempt a 14-day Strava sync on app open | Replace entire body with B-024 in section 4 | None | Preserve current type |
| #25 | [US-025] Find matches for unmatched scheduled workouts | No change in this batch | None | Preserve current type |
| #26 | [US-026] Confirm every activity match | No change in this batch | None | Preserve current type |
| #27 | [US-027] Use head-unit reading or FIT upload as fallbacks | Replace entire body with B-027 in section 4 | `P1` | Preserve current type |
| #28 | [US-028] Handle sync and import failures | Replace entire body with B-028 in section 4 | None | Preserve current type |
| #29 | [US-029] Determine workout completion | No body change; add exact comment C-029 in section 5 | None | Preserve current type |
| #30 | [US-030] Add session RPE | No body change; add exact comment C-030 in section 5 | None | Preserve current type |
| #31 | [US-031] Report pain | Replace entire body with B-031 in section 4 | None | Preserve current type |
| #32 | [US-032] Report illness | Replace entire body with B-032 in section 4 | None | Preserve current type |
| #33 | [US-033] Reschedule training | Append note N-033 in section 4 | None | Preserve current type |
| #34 | [US-034] Review proposed plan adaptations | Append note N-034 in section 4 | None | Preserve current type |
| #35 | [US-035] Handle missed sessions without stacking | Append note N-035 in section 4 | None | Preserve current type |
| #36 | [US-036] Retain plan history | Replace entire body with B-036 in section 4 | None | Preserve current type |
| #37 | [US-037] Store the engine in separate files | No change in this batch | None | Preserve current type |
| #38 | [US-038] Allow approved users to edit engine fields | No body/comment/type/state change; add label only after separate approval | `Later` | Preserve current type |
| #39 | [US-039] Validate and version engine rule sets | Replace entire body with B-039 in section 4 | `acceptance` | Preserve current type |
| #40 | [US-040] Define engine-editing permissions | No body/comment/type/state change; add label only after separate approval | `Later` | Preserve current type |
| #41 | [US-041] Use the core workflows on web and desktop | Replace entire body with B-041 in section 4 | None | Preserve current type |
| #42 | [US-042] Protect rider data with baseline security controls | Replace entire body with B-042 in section 4 | `P0`, `security` | Preserve current type |
| #43 | [US-043] Manage privacy and data requests | Replace entire body with B-043 in section 4 | `P0`, `acceptance` | Preserve current type |
| #44 | [US-044] Register and document development stubs | Replace entire body with B-044 in section 4 | None | Preserve current type |
| #45 | [US-045] Enforce modular boundaries | Replace entire body with B-045 in section 4 | None | Preserve current type |

Closed implementation issues #58, #61, #63, #65, and #67 remain unchanged as history. Possible future closures or reopening of #21, #36, #37, or #45 require their remaining evidence and Eyup’s explicit approval. #37 must not be reopened in this batch.

## 4. Exact body replacements and appended notes

The supplement link used in every complete replacement body is:

````````text
[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

For replacement bodies, the link is placed as a separate final paragraph after the story content. For appended notes, the link is the final line of the appended block.

### B-001 — complete replacement body for #1

````````markdown
# US-001 - Create and access a rider profile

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

**As an** owner, **I want** to create and access my own profile on web or desktop, **so that** I can use the training app with my own data. Web/LAN is the current-milestone overlay only; the original web-or-desktop scope remains recorded below as deferred criteria.

### Scope

- The current milestone supports one authenticated owner on web/LAN as an overlay on the original web-or-desktop profile scope.
- Multiple riders and the original second-rider criterion are Later. Desktop priority, packaging, and timing remain open product decisions, not deleted history.

### Draft acceptance criteria

- [ ] The owner can bootstrap or register, sign in, sign out, and recover the account.
- [ ] Anonymous access is denied and sessions are protected.
- [ ] The profile is available on the supported web/LAN client.
- [ ] Account recovery and session revocation have authorization tests.

### Deferred criteria retained for later review

- [ ] **Original desktop criterion, deferred:** the profile is available on the supported web **and desktop** clients. Web/LAN satisfies only the current-milestone overlay; desktop priority, packaging, operating systems, and timing require Eyup's separate decision.
- [ ] **Original multi-rider criterion, deferred:** a second rider can create a separate profile. This moves to the Later multi-rider issue and requires Gate C.

### Open points / dependencies

- Registration and authentication methods, including whether public registration closes after owner bootstrap.
- Profile fields and account-recovery flow.
- Browser support matrix, desktop operating-system support matrix, packaging, priority, and timing; no sequence is selected.
- Cross-rider criteria are deferred to the Later multi-rider issue.

### Implementation note

No production authentication, account recovery, protected-session system, or LAN deployment is implemented by the current local prototype. These are P0 requirements for the single-owner LAN milestone.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-002 — complete replacement body for #2

````````markdown
# US-002 - Keep rider data isolated

```yaml
id: US-002
title: Keep rider data isolated
epic: Rider access
release: V1
status: confirmed-with-open-detail
validation: none
requirements: [D01, NFR-SEC-01, O01]
```

### User story

**As an** owner, **I want** my profiles, plans and activities to be visible only to me, **so that** anonymous or unauthorized clients cannot access my personal data.

### Scope

- Authenticated owner privacy and no anonymous access are required for the current LAN milestone.
- Ownership boundaries are preserved. Cross-rider isolation and sharing tests move to the Later multi-rider issue.

### Draft acceptance criteria

- [ ] Anonymous clients cannot read or change owner profiles, plans or activities.
- [ ] Imports, exports and engine edits enforce the owner boundary.
- [ ] Authorization, recovery, and session-revocation checks are covered by tests.

### Open points / dependencies

- Whether any shared access or roles are required in the Later multi-rider product.
- Ownership rules for shared engine rule sets are Later.
- Current owner bootstrap, recovery, and session boundaries require design approval.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-004 — complete replacement body for #4

````````markdown
# US-004 - Complete import-first onboarding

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

### Current LAN scope note

Production manual onboarding is required when no approved import source is available. Deployed runtime must not depend on `SYNTHETIC_RIDER`, Sam Example, or fixture identities. Synthetic fixtures may remain clearly marked in tests. The current web prototype still contains synthetic identity data, so this criterion remains open.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-011 — complete replacement body for #11

````````markdown
# US-011 - Complete safety screening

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
- Qualified sports-medicine review is required before any actionable real-rider plan, including Eyup’s single-owner LAN pilot.

### Draft acceptance criteria

- [ ] Screening wording has documented professional approval.
- [ ] The outcome produces explicit allowed, modified or blocked behavior.
- [ ] The rider receives clear next-step information.
- [ ] Only necessary screening data is retained.

### Open points / dependencies

- Final clinical wording and urgency escalation.
- Screening outcome names and storage.
- Review and expiry of screening answers.

### Current release-gate note

Gate A applies before real data and Gate B before an actionable plan. Prototype implementation or merge evidence does not satisfy qualified-review approval.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-019 — complete replacement body for #19

````````markdown
# US-019 - Represent a structured workout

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

### Current Karoo implementation note

PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, with final feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`. KarooMCP PR #27 added FIT/HR capability, but TrainAIR still maps only exact `synthetic_steady` power-fraction steps. HR, cadence, distance, absolute-power, and non-steady conversions remain fail-closed pending explicit decisions.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-020 — complete replacement body for #20

````````markdown
# US-020 - Send a workout to Karoo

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

### Current Karoo implementation note

PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, with final feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`. KarooMCP PR #27 added FIT/HR capability, but TrainAIR still maps only exact `synthetic_steady` power-fraction steps. HR, cadence, distance, absolute-power, and non-steady conversions remain fail-closed pending explicit decisions.

Live TrainAIR-initiated Karoo/Hammerhead OAuth, workout staging, playback, and approved production targets remain open. Migration `006_karoo_export_retries.sql` and the evidence reported in the PR #70 body do not constitute live acceptance.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-021 — complete replacement body for #21

````````markdown
# US-021 - Validate workouts before Karoo export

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

### Current Karoo implementation note

PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, with final feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`. KarooMCP PR #27 added FIT/HR capability, but TrainAIR still maps only exact `synthetic_steady` power-fraction steps. HR, cadence, distance, absolute-power, and non-steady conversions remain fail-closed pending explicit decisions.

The supported exact `synthetic_steady` validation subset has merged implementation evidence. This issue remains open until Eyup explicitly accepts the behavior; PR #70 being merged is not acceptance.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-022 — complete replacement body for #22

````````markdown
# US-022 - Keep Karoo integration replaceable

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

### Current Karoo implementation note

PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, with final feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`. KarooMCP PR #27 added FIT/HR capability, but TrainAIR still maps only exact `synthetic_steady` power-fraction steps. HR, cadence, distance, absolute-power, and non-steady conversions remain fail-closed pending explicit decisions.

The device-independent adapter is merged, but an independent second-adapter proof and live Karoo acceptance remain open.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-023 — complete replacement body for #23

````````markdown
# US-023 - Connect a Strava account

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

### Current Strava decision note

Manual sync first is the recommendation. Automatic 14-day synchronization on every app open remains unimplemented pending Strava terms, scopes, privacy, retention, rate-limit, caching, and trigger review. No automatic behavior is approved by this note.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-024 — complete replacement body for #24

````````markdown
# US-024 - Attempt a 14-day Strava sync on app open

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

### Current Strava decision note

Manual sync first is the recommendation. Automatic 14-day synchronization on every app open remains unimplemented pending Strava terms, scopes, privacy, retention, rate-limit, caching, and trigger review. No automatic behavior is approved by this note.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-027 — complete replacement body for #27

````````markdown
# US-027 - Use head-unit reading or FIT upload as fallbacks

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

### Current sequencing note

FIT import and failure handling follow the single-owner LAN architecture, authentication, HTTPS deployment, and data-protection work. They must not precede those release blockers.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-028 — complete replacement body for #28

````````markdown
# US-028 - Handle sync and import failures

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

### Current sequencing note

FIT import and failure handling follow the single-owner LAN architecture, authentication, HTTPS deployment, and data-protection work. They must not precede those release blockers.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-031 — complete replacement body for #31

````````markdown
# US-031 - Report pain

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

### Current release-gate note

This remains a Gate B safety blocker before actionable real-rider plans. Pain-data retention, minimization, privacy, and escalation wording require explicit review.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-032 — complete replacement body for #32

````````markdown
# US-032 - Report illness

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

### Current release-gate note

This remains a Gate B safety blocker before actionable real-rider plans. Illness-data retention, minimization, privacy, and escalation wording require explicit review.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-036 — complete replacement body for #36

````````markdown
# US-036 - Retain plan history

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

### Implementation note

Saved-plan history is implemented in the merged local prototype under issue #61, including previous versions, change reason/date, rule-set version, and note exclusion. Retention period, audit detail, privacy, LAN persistence controls, and Eyup acceptance remain open, so US-036 remains open.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-039 — complete replacement body for #39

````````markdown
# US-039 - Validate and version engine rule sets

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

### Current implementation note

Rule-schema validation, semantic version metadata, canonical content hashes, and tamper-rejection tests provide current prototype evidence. Production activation, rollback, audit, ownership, and explicit approval remain open.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-041 — complete replacement body for #41

````````markdown
# US-041 - Use the core workflows on web and desktop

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

**As an** owner, **I want** to use the core V1 workflows on web and desktop, **so that** I can create, view and manage my plan on the supported clients. Web/LAN is the current-milestone overlay only; desktop priority, packaging, and timing remain open product decisions.

### Scope

- Web/LAN is the current-milestone overlay on the original web-and-desktop scope; it does not withdraw desktop criteria.
- Original web-and-desktop acceptance criteria are retained below as deferred/open. Desktop priority, packaging, operating systems, and timing are open decisions. Mobile and multi-rider expansion are Later.

### Draft acceptance criteria

- [ ] Approved V1 workflows are available on the web/LAN client.
- [ ] Owner authorization is enforced consistently.
- [ ] Device export and activity import use the same module contracts.
- [ ] Supported platforms are documented, with desktop priority explicitly decided.

### Deferred criteria retained for later review

- [ ] **Original desktop criterion, deferred:** confirmed V1 workflows are available on both target clients, web **and desktop**. The web/LAN criterion above covers only the current-milestone overlay; desktop priority, packaging, operating systems, offline behavior, and timing require Eyup's separate decision.

### Open points / dependencies

- Web browser matrix.
- Desktop packaging and operating systems.
- Whether offline behavior is required.

### Implementation note

The local web workflow saves/restores plans, decisions, and read-only versions in single-rider local mode under merged issue #61. Production authentication, LAN deployment, desktop packaging, the full platform matrix, and other open criteria remain pending, so this story stays open.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-042 — complete replacement body for #42

````````markdown
# US-042 - Protect rider data with baseline security controls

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

### Current release-blocker note

This is a P0 blocker for the single-owner LAN milestone before real data. The threat model must cover owner authentication, recovery, sessions, CSRF, HTTPS reverse proxy, Host/Origin validation, encryption, secrets, audit, monitoring, incident response, and rollback. Multi-rider tenancy is Later, but ownership boundaries must be preserved.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-043 — complete replacement body for #43

````````markdown
# US-043 - Manage privacy and data requests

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

### Current release-blocker note

This is a P0 blocker before real data on the LAN. Retention, deletion, backup/restore, third-party handling, support access, and privacy review must be approved for the single owner. Cross-rider privacy expansion is Later.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-044 — complete replacement body for #44

````````markdown
# US-044 - Register and document development stubs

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

### Current LAN registration note

Before implementation, register planned authentication/session and reverse-proxy/deployment stubs with purpose, location, limitations, intended replacement, owner, review cadence, and removal criteria. No such production controls are implemented by this documentation change.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### B-045 — complete replacement body for #45

````````markdown
# US-045 - Enforce modular boundaries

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

### Current module-map note

Extend the module map to authentication, sessions, reverse proxy, storage, and deployment adapters. These remain outside the pure deterministic engine, which stays network- and authentication-independent. Older prototype closure evidence is insufficient for the LAN architecture.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-005 — exact appended block for #5

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current pilot-scope decision

The existing goal contract is unchanged. Whether the first real pilot is limited to the 8-week `raise_ftp` slice is an open Eyup decision. This story must not be silently narrowed, merged, or deleted; any deferral requires an explicit Later decision.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-007 — exact appended block for #7

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current pilot-scope decision

The existing 8/12-week non-event contract is unchanged. Whether the first real pilot offers only 8 weeks is an open Eyup decision. Do not silently remove the 12-week option; record any deferral explicitly as Later.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-014 — exact appended block for #14

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current pilot-scope decision

The existing goal contract is unchanged. Whether the first real pilot is limited to the 8-week `raise_ftp` slice is an open Eyup decision. This story must not be silently narrowed, merged, or deleted; any deferral requires an explicit Later decision.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-016 — exact appended block for #16

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current pilot-scope decision

The existing goal contract is unchanged. Whether the first real pilot is limited to the 8-week `raise_ftp` slice is an open Eyup decision. This story must not be silently narrowed, merged, or deleted; any deferral requires an explicit Later decision.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-017 — exact appended block for #17

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current pilot-scope decision

The existing goal contract is unchanged. Whether the first real pilot is limited to the 8-week `raise_ftp` slice is an open Eyup decision. This story must not be silently narrowed, merged, or deleted; any deferral requires an explicit Later decision.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-033 — exact appended block for #33

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current release-gate note

This remains a Gate B adaptation blocker before actionable real-rider plans. Preserve rider confirmation, completed-activity history, and fail-closed behavior; do not invent numeric adaptation rules.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-034 — exact appended block for #34

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current release-gate note

This remains a Gate B adaptation blocker before actionable real-rider plans. Preserve rider confirmation, completed-activity history, and fail-closed behavior; do not invent numeric adaptation rules.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

### N-035 — exact appended block for #35

Append after the final existing body line, with one blank line before this block:

````````markdown
### Current release-gate note

This remains a Gate B adaptation blocker before actionable real-rider plans. Preserve rider confirmation, completed-activity history, and fail-closed behavior; do not invent numeric adaptation rules.

[Single-rider home-LAN requirements supplement](https://github.com/Limbeckx/TrainAIR/blob/main/docs/requirements/Single_Rider_LAN_Supplement.md)
````````

## 5. Exact comments

### C-020 — exact new comment for #20

````````text
PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`; feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`. GitHub verifies PR CI run `52532183997` and main CI run `52593917525`, both successful. PR #70 body reports 382 Python/contract tests, 53 web tests, a successful web build, clean-wheel smoke with migrations 001-006, and final exact-head review. The reported final-head review is not independently verified: it is absent from GitHub submitted reviews/review threads, and the only visible PR comment covers earlier head `3553f45…`. These reported results were not rerun for this documentation-only PR. Live TrainAIR-initiated Karoo/Hammerhead OAuth, workout staging, playback, and approved production targets remain open. Keeping this issue open for live acceptance.
````````

### C-021 — exact new comment for #21

````````text
PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`; feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`. Migration `006_karoo_export_retries.sql`, explicit failed-only retry, preserved attempt history, and fail-closed handling for `unknown`/staged/in-flight outcomes are in `main`. GitHub verifies PR CI run `52532183997` and main CI run `52593917525`, both successful. PR #70 body reports final exact-head review, but that review is not independently verified in GitHub submitted reviews/review threads; the only visible PR comment covers earlier head `3553f45…`. The supported exact `synthetic_steady` validation subset has merged implementation evidence; HR, cadence, distance, absolute-power, and non-steady conversions remain rejected pending decisions. Keeping this issue open until Eyup explicitly accepts the behavior.
````````

### C-022 — exact new comment for #22

````````text
PR #70 is merged at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`; feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`. GitHub verifies PR CI run `52532183997` and main CI run `52593917525`, both successful. The device-independent adapter and its contract/API evidence are merged. PR #70 body reports final exact-head review, but that review is not independently verified in GitHub submitted reviews/review threads; the only visible PR comment covers earlier head `3553f45…`. A second independent adapter has not been demonstrated, and live Karoo acceptance remains open. Keeping this issue open for second-adapter proof and live acceptance.
````````

### C-029 — exact new comment for #29

````````text
The single-rider LAN release-acceptance checklist is proposed as plan-local issue N8 in `docs/engine/SINGLE_RIDER_LAN_ISSUE_PLAN.md`; no new issue has been created yet. After N8 is created, add a second comment containing its actual GitHub issue URL. Manual rider-reported session status remains distinct from activity-matched completion. Activity import/matching, completion thresholds/load calculation, manual override resolution, and adaptation remain open; keep this issue open.
````````

### C-030 — exact new comment for #30

````````text
The single-rider LAN release-acceptance checklist is proposed as plan-local issue N8 in `docs/engine/SINGLE_RIDER_LAN_ISSUE_PLAN.md`; no new issue has been created yet. After N8 is created, add a second comment containing its actual GitHub issue URL. Manual session RPE remains distinct from training-load calculation. RPE timing/editing decisions, load formula, progression/adaptation effects, and activity-linked RPE remain open; keep this issue open.
````````

## 6. Complete proposed bodies for ten new TrainAIR issues

These are complete drafts, not created issues. Plan-local IDs N1–N10 must be replaced with actual GitHub issue numbers and URLs after any approved creation. Create missing labels before applying them. Use the exact existing issue type named in each heading; do not invent another type. For each issue whose **Placement** explicitly permits creation in the approved batch, create it in **open** state with the exact title, body, labels, and type below. N9 and N10 are Later-only and must not be created in the current Gate A batch unless Eyup separately approves tracking them now. Do not close any existing issue as part of creation.

### N1 — Complete requirements DOCX and pilot-readiness synchronization

- **Exact title:** `Complete requirements DOCX and pilot-readiness synchronization`
- **Exact issue type:** `Task`
- **Exact labels:** `P0`, `documentation`
- **Placement:** create after Eyup approves this batch; no existing issue is replaced.

````````markdown
## Objective

Independently extract and verify `docs/requirements/Cycling_Training_App_Requirements_v2.docx`, resolve the reported header/document-control discrepancy only through a separately approved controlled correction, and complete `docs/engine/REAL_USER_PILOT_READINESS.md` with the single-owner authenticated LAN option, B17 mapping, and Gates A/B/C.

## Required work

1. Record the DOCX binary hash and independently extracted header, document-control table, and relevant sections before proposing any correction.
2. Do not assert version 2.0, 2.4, or 2.5 as corrected until the binary evidence supports it.
3. Obtain Eyup's separate approval before modifying the DOCX.
4. Retrieve the complete current `REAL_USER_PILOT_READINESS.md` without truncation and add the LAN option between local-only Option A and multi-rider Option B, including B17 and Gates A/B/C.
5. Preserve all existing numeric-rule, safety, privacy, actionability, and acceptance gates.

## Acceptance criteria

- [ ] The DOCX binary and extracted document-control evidence are recorded and independently reviewed.
- [ ] Any DOCX correction has separate Eyup approval and a controlled version record; otherwise the discrepancy remains explicitly open.
- [ ] The complete readiness document contains the reviewed single-owner LAN option, B17 mapping, and Gates A/B/C, or Eyup explicitly records a deferral.
- [ ] Independent review is recorded.
- [ ] No runtime code, migration, network configuration, deployment, or live provider state changes.

## Relationships

Related to #1, #2, #41, #42, and #43. This is a Gate A documentation/control prerequisite, not approval for real data.
````````

### N2 — Define single-rider LAN architecture, owner-account model, and threat model

- **Exact title:** `Define single-rider LAN architecture, owner-account model, and threat model`
- **Exact issue type:** `Task`
- **Exact labels:** `P0`, `security`
- **Placement:** create after Eyup approves this batch; architecture approval precedes N3/N4 implementation.

````````markdown
## Objective

Define the approved trust boundaries and owner-account model for one authenticated owner on Eyup's home LAN before implementing account or deployment controls.

## Required design coverage

- Owner bootstrap and whether registration closes afterward; Eyup's decision remains open.
- Sign-in, sign-out, recovery, session expiry/revocation, secure cookies, CSRF, and authorization tests.
- LAN hostname/TLS, HTTPS reverse proxy, same-origin frontend/API, validated Host/Origin, and LAN-only firewall.
- Storage encryption, secret handling, backup/restore, retention/deletion, audit, monitoring, incident response, support, and rollback.
- Coordinated KarooMCP HTTPS callbacks while keeping TrainAIR owner authentication distinct from Hammerhead OAuth.
- Gate A before real data, Gate B before actionable plans, and Gate C before multi-rider or internet expansion.
- Explicit Later boundaries; do not choose desktop priority, packaging, or timing, or multi-rider/internet timing here.

## Acceptance criteria

- [ ] Architecture and threat model are complete and independently reviewed.
- [ ] Eyup explicitly approves the architecture before implementation.
- [ ] Registration policy and other preserved open decisions are recorded rather than silently decided.
- [ ] Links to #1, #2, #41, #42, and #43 are included.
- [ ] No implementation, deployment, live OAuth, or Hammerhead mutation occurs under this design issue.
````````

### N3 — Implement owner registration, sign-in/sign-out, recovery, and protected sessions

- **Exact title:** `Implement owner registration, sign-in/sign-out, recovery, and protected sessions`
- **Exact issue type:** `Feature`
- **Exact labels:** `P0`, `security`
- **Placement:** create only with N2; implementation requires separate approval of N2 and Eyup's registration-policy decision.

````````markdown
## Objective

Implement the separately approved owner-account design with no anonymous access to owner data.

## Required behavior

- Owner bootstrap/registration matching Eyup's approved policy.
- Sign-in, sign-out, account recovery, protected sessions, secure cookies, CSRF protection, expiry, and revocation.
- Authorization on every owner-data, import, export, engine-edit, and administrative path.
- Synthetic fixtures remain test-only and must not become production identities.

## Acceptance criteria

- [ ] Owner can complete every approved account and recovery flow.
- [ ] Anonymous, stale, revoked, and cross-boundary requests fail closed.
- [ ] Session/cookie/CSRF behavior and authorization tests pass.
- [ ] Public registration behavior matches Eyup's explicit decision.
- [ ] Secrets are absent from source, client responses, fixtures, and logs.
- [ ] No real data or actionable-plan gate is bypassed.

## Relationships

Depends on N2; relates to #1 and #42. Implementation and deployment require separate explicit approval.
````````

### N4 — Deploy TrainAIR behind an HTTPS reverse proxy in LXC/VM

- **Exact title:** `Deploy TrainAIR behind an HTTPS reverse proxy in LXC/VM`
- **Exact issue type:** `Task`
- **Exact labels:** `P0`, `deployment`, `security`
- **Placement:** create only with N2; execution requires a separately approved architecture/deployment batch.

````````markdown
## Objective

Implement only the approved single-owner LAN deployment design; do not expose TrainAIR to the internet.

## Required controls

- HTTPS reverse proxy with same-origin frontend/API traffic.
- LAN-only firewall and no direct external access to ports `4173` or `8787`.
- Validated Host/Origin, secure session/CSRF controls, and protected secret injection.
- Coordinated KarooMCP `HAMMERHEAD_PUBLIC_BASE_URL` and exact Hammerhead HTTPS callback.
- Local loopback development defaults remain unchanged.
- Backup, health checks, monitoring, rollback runbook, and named support ownership.

## Acceptance criteria

- [ ] External HTTPS and exact callback checks pass.
- [ ] Direct application ports are unreachable from the LAN as required by the approved design.
- [ ] Invalid Host/Origin and insecure session attempts fail closed.
- [ ] Local loopback defaults are unchanged.
- [ ] No internet exposure occurs.
- [ ] Backup and rollback are tested and evidenced.
- [ ] No live OAuth or Hammerhead workout mutation occurs without separate approval.

## Relationships

Depends on N2 and N3; relates to #42 and #44. This issue does not itself authorize deployment.
````````

### N5 — Replace synthetic runtime identity with production manual onboarding

- **Exact title:** `Replace synthetic runtime identity with production manual onboarding`
- **Exact issue type:** `Feature`
- **Exact labels:** `P0`
- **Placement:** create after Eyup approves this batch; implementation follows the approved account/onboarding design.

````````markdown
## Objective

Remove deployed dependence on `SYNTHETIC_RIDER`, Sam Example, and fixture values while retaining clearly marked synthetic fixtures in tests.

## Required behavior

- Reviewed manual onboarding when no approved import source is available.
- Import-optional behavior without silently inventing missing values.
- Contract-valid owner/profile data and explicit rider confirmation.
- Clear separation between synthetic test fixtures and production runtime data.

## Acceptance criteria

- [ ] No synthetic identity is required or displayed as a real account.
- [ ] Manual onboarding completes with contract-valid data.
- [ ] Missing values and unsupported imports fail closed without invented values.
- [ ] Synthetic fixtures remain confined to clearly marked tests.
- [ ] Existing numeric, safety, and actionability gates are unchanged.

## Relationships

Relates to #1 and #4; depends on the approved N2/N3 owner model. Real data still requires Gate A.
````````

### N6 — Add encryption and tested backup, restore, retention, and deletion

- **Exact title:** `Add encryption and tested backup, restore, retention, and deletion`
- **Exact issue type:** `Task`
- **Exact labels:** `P0`, `security`
- **Placement:** create after Eyup approves this batch; required before Gate A real data.

````````markdown
## Objective

Specify and implement the approved owner-scoped storage controls before real data.

## Required controls

- Encryption in transit and at rest, with reviewed key/secret handling.
- Tested backup and fresh restore procedures.
- Eyup-approved retention schedule and deletion behavior, including backups and third-party data where applicable.
- Recovery procedure, access auditing, and separation of synthetic fixtures from real data.

## Acceptance criteria

- [ ] Encryption and access controls are independently verified.
- [ ] A fresh restore succeeds and is evidenced.
- [ ] Retention and deletion are tested, including their backup/third-party boundaries.
- [ ] Secrets never appear in source, client responses, fixtures, or logs.
- [ ] No synthetic fixtures mix with real data.
- [ ] Eyup approves retention periods and deletion scope; they are not invented here.

## Relationships

Relates to #36, #42, and #43. Required for Gate A; does not approve actionable plans under Gate B.
````````

### N7 — Add Gate A audit logging, monitoring, incident response, and support runbook

- **Exact title:** `Add Gate A audit logging, monitoring, incident response, and support runbook`
- **Exact issue type:** `Task`
- **Exact labels:** `P0`, `security`, `deployment`
- **Placement:** create after Eyup approves this batch; required before Gate A real data.

````````markdown
## Objective

Provide the operations controls required by Gate A before real data. This issue is P0; production-scale enhancements are not silently included or deferred.

## Required Gate A controls

- Approved security/export audit events with secret redaction and protected retention.
- Health monitoring, alert path, and backup-check visibility appropriate to the single-owner LAN.
- Incident response, rollback, support ownership, and escalation runbook.
- Verification that credentials, tokens, rider-only notes, and sensitive payloads never appear in logs.

## Acceptance criteria

- [ ] Audit and alert tests pass for the approved single-owner LAN scope.
- [ ] Secrets and sensitive rider data never appear in logs or alerts.
- [ ] Incident response and rollback exercises are evidenced.
- [ ] Eyup approves the support and incident runbook and assigns named ownership.
- [ ] Audit retention/privacy review is complete.
- [ ] These controls are accepted before real data under Gate A.

## Deferred enhancement

Any production-scale SIEM, hosted monitoring, advanced analytics, or multi-rider support tooling requires a separate Later issue and must not weaken this Gate A item.

## Relationships

Relates to #42, #43, N4, and N6. Required for Gate A; Gate B audit/rollback evidence remains separate.
````````

### N8 — Create the single-rider LAN release-acceptance checklist

- **Exact title:** `Create the single-rider LAN release-acceptance checklist`
- **Exact issue type:** `Task`
- **Exact labels:** `P0`, `acceptance`
- **Placement:** create after Eyup approves this batch; fill actual links to N1–N7 after those issues exist.

````````markdown
## Objective

Record Gate A and Gate B evidence separately. Merged prototype code is not real-data or actionable-plan approval.

## Required checklist

- Gate A: approved pilot charter, named owners/reviewers, owner access, production onboarding, security/privacy controls, encrypted storage, tested backup/restore/deletion, audit logging, monitoring, incident response, support runbook, LAN deployment, and rollback.
- Gate B: production numeric rules, qualified safety/cycling review, resolved-slot behavior, rider confirmations, actionability activation, audit, and rollback.
- Gate C remains separate for multi-rider or internet expansion.
- Preserve #20 for live Karoo acceptance, #21 for Eyup acceptance, and #22 for second-adapter proof.

## Acceptance criteria

- [ ] Every item has a named owner and evidence link.
- [ ] Real data and actionable plans receive separate explicit Eyup approvals.
- [ ] No unchecked item is represented as satisfied by CI or merge status alone.
- [ ] Links to #11, #15, #20, #21, #22, #39, #42, and #43 are included.
- [ ] Actual links to N1–N7 are added after those issues are created.

## Relationships

This checklist coordinates evidence; it does not close any linked issue or approve a release by itself.
````````

### N9 — Add multiple rider accounts and cross-rider authorization tests

- **Exact title:** `Add multiple rider accounts and cross-rider authorization tests`
- **Exact issue type:** `Feature`
- **Exact labels:** `Later`, `security`
- **Placement:** Later only; do not create in the current Gate A batch unless Eyup explicitly requests tracking now. Gate C approval is required before implementation.

````````markdown
## Objective

Define and test multiple-rider behavior only after separate Gate C approval. This is deferred from the current single-owner LAN milestone.

## Required design and tests

- Tenancy, isolation, ownership, sharing, recovery, support access, and cross-rider privacy.
- Cross-rider authorization tests for profiles, plans, activities, imports, exports, engine edits, and administration.
- Explicit migration from owner-boundary preservation to the approved multi-rider model.

## Acceptance criteria

- [ ] Gate C approval is recorded before implementation.
- [ ] Cross-rider read/write attempts fail closed.
- [ ] Sharing/recovery/support behavior matches Eyup's approved model.
- [ ] Deferred original criteria from #1, #2, and #41 remain linked and visible.
- [ ] No current single-owner Gate A/B control is weakened.
````````

### N10 — Evaluate internet exposure and a public threat model

- **Exact title:** `Evaluate internet exposure and a public threat model`
- **Exact issue type:** `Task`
- **Exact labels:** `Later`, `security`
- **Placement:** Later only; do not create in the current Gate A batch unless Eyup explicitly requests tracking now. Separate Gate C approval is required before any public endpoint.

````````markdown
## Objective

Evaluate internet exposure only as a separate Later/Gate C product decision; it is not part of the home-LAN pilot.

## Required assessment

- Public TLS, identity, abuse, rate limiting, monitoring, incident response, and support.
- Data transfers, hosted processors, retention/deletion, legal/privacy review, and public threat modeling.
- Explicit rollback to a LAN-only configuration.

## Acceptance criteria

- [ ] Separate Gate C approval exists before any public endpoint.
- [ ] Public threat model and legal/privacy review are complete.
- [ ] Abuse/rate-limit/monitoring/incident tests pass.
- [ ] Data-transfer and retention boundaries are approved.
- [ ] LAN-only rollback is tested.
- [ ] No internet exposure occurs under the current milestone.
````````

## 7. Exact KarooMCP comment drafts — no mutation performed

Re-verify the KarooMCP repository, issue state, current `main`, and existing comments immediately before any separately approved mutation. The TrainAIR documentation PR does not change KarooMCP.

### K17 — exact proposed comment for KarooMCP #17

````````text
Read-only re-check on 2026-12-29 found KarooMCP `main` at `01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55`; this supersedes the issue body's older `30f2725…` review reference for current-head tracking. Earlier live OAuth success does not prove current TrainAIR workout creation, FIT/HR import, playback, update/delete, or cleanup. Fresh LXC install/reboot/update/rollback, non-default settings, physical ARM64, exact HTTPS callback, live workout/FIT/HR/platform checks, and upstream submission remain open acceptance work. No KarooMCP issue or live provider state was changed by the TrainAIR documentation PR.
````````

### K26 — exact proposed action for KarooMCP #26

No comment or state mutation is proposed. Leave #26 closed because FIT/HR implementation merged in PR #27, provided KarooMCP #17 explicitly retains live FIT/HR acceptance. Re-verify that relationship before any future closure decision.

## 8. Decisions required before mutation

1. Approve or change the 8-week `raise_ftp`-only pilot recommendation versus the existing four goals and 8/12-week options.
2. Decide whether public registration closes after owner bootstrap.
3. Decide desktop priority, packaging, operating systems, and timing without deleting the retained desktop criteria or implying a sequence.
4. Decide Strava manual-sync-first scope and its terms, privacy, retention, rate-limit, caching, and trigger rules.
5. Ratify merged PR #70 and decide whether #37 should be reopened; PR #69's body says it did not close #37, while GitHub records a separate manual closure event with no commit ID, so do not infer causation or reopen it in this batch.
6. Approve creation of the missing labels and each exact issue/comment/body mutation in a separate request.
7. Decide whether to create Later tracking issues N9/N10 now or only when Gate C planning begins.

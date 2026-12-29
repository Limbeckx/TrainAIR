# Single-rider LAN issue-mutation proposal

**Status:** proposal only. No issue, label, comment, or issue state was changed by the documentation PR.

**Baseline:** TrainAIR `main` at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, reviewed 2026-12-29.

**Related scope:** `docs/requirements/Single_Rider_LAN_Supplement.md`.

## 1. Mutation rules

- Delete no issues.
- Do not close or reopen anything during the documentation PR.
- Reuse existing labels where possible. `P0`, `P1`, `Later`, `documentation`, `security`, `deployment`, and `acceptance` are proposed labels, not claims that they already exist.
- Use the repository's existing `Task` and `Feature` issue types where appropriate.
- Update an existing user-story issue from its corresponding individual story file rather than creating a duplicate story issue.
- Require Eyup's explicit approval for each mutation batch, every merge, and every live provider test.

## 2. Existing TrainAIR issues

Where “Update body” is listed below, replace the issue body with the updated individual story content in this PR, preserving the issue title and adding a link to the single-rider LAN supplement. Where “Add the note” is listed, append that story note instead. Add one evidence comment only where explicitly listed.

| Issue | Current title | Proposed action and exact change |
|---|---|---|
| #1 | `[US-001] Create and access a rider profile` | Update body from US-001. Current milestone is one authenticated owner on web/LAN with recovery and protected sessions. Move the second-rider criterion to the new Later multi-rider issue. Add proposed labels `P0`, `security`. |
| #2 | `[US-002] Keep rider data isolated` | Update body from US-002. Require owner privacy and no anonymous access now; preserve ownership boundaries and move cross-rider tests to Later. Add `P0`, `security`. |
| #3 | `[US-003] Restrict V1 to adults` | No body change in this pass. Keep open and revalidate during the architecture and Gate A review. |
| #4 | `[US-004] Complete import-first onboarding` | Update body from US-004. Add production manual onboarding and removal of synthetic runtime identities while retaining synthetic fixtures in tests. Add `P0`. |
| #5 | `[US-005] Select a supported goal` | Add the US-005 open-scope note. Keep all four goals unchanged until Eyup decides whether the first pilot is only 8-week `raise_ftp`. No silent narrowing. |
| #6 | `[US-006] Provide event details` | No body change in this pass. Keep open and revalidate if event planning remains in the approved pilot. |
| #7 | `[US-007] Choose a non-event plan length` | Add the US-007 open-scope note. Keep 8/12-week behavior unchanged pending Eyup's pilot-scope decision. |
| #8 | `[US-008] Confirm recent riding history` | No body change in this pass. Keep open and revalidate during architecture and Gate A review. |
| #9 | `[US-009] Confirm effort measurement and equipment` | No body change in this pass. Keep open and revalidate during architecture and Gate A review. |
| #10 | `[US-010] Confirm training availability` | No body change in this pass. Keep open and revalidate during architecture and Gate A review. |
| #11 | `[US-011] Complete safety screening` | Update body from US-011. Require qualified review before any actionable real-rider plan, including Eyup's single-owner LAN pilot, not only before release to other riders. Add `P0`, `acceptance`. |
| #12 | `[US-012] Generate a deterministic training plan` | No body change in this pass. Keep open and preserve existing deterministic and fail-closed evidence. |
| #13 | `[US-013] View the training plan` | No body change in this pass. Keep open and revalidate against the approved web/LAN flow. |
| #14 | `[US-014] Create an event plan` | Add the US-014 open-scope note. Do not remove event planning until Eyup explicitly narrows the pilot. |
| #15 | `[US-015] Create a raise-FTP plan` | Keep open with no requirement change. Link it from the new single-rider LAN acceptance issue and preserve the existing 8-week prototype boundary. |
| #16 | `[US-016] Create a get-fit plan` | Add the US-016 open-scope note. Do not remove or merge this goal without Eyup's decision. |
| #17 | `[US-017] Create a ride-farther plan` | Add the US-017 open-scope note. Do not remove this goal without Eyup's decision. |
| #18 | `[US-018] Explain plan feasibility` | No body change in this pass. Keep open and preserve the rule against invented feasibility thresholds. |
| #19 | `[US-019] Represent a structured workout` | Update body from US-019 with the PR #70 implementation note. Record that KarooMCP FIT/HR capability does not expand TrainAIR's exact `synthetic_steady`-only mapping. |
| #20 | `[US-020] Send a workout to Karoo` | Update body from US-020 and add the final-evidence comment in section 3. Keep open for live Karoo acceptance and approved production targets. Add `acceptance`. |
| #21 | `[US-021] Validate workouts before Karoo export` | Update body from US-021 and add the final-evidence comment in section 3. PR #70 is merged; keep open until Eyup explicitly accepts the behavior. Do not close in this pass. |
| #22 | `[US-022] Keep Karoo integration replaceable` | Update body from US-022 and add the final-evidence comment in section 3. Keep open for second-adapter proof and live acceptance. |
| #23 | `[US-023] Connect a Strava account` | Update body from US-023. Require terms, privacy, retention, scopes, and trigger decisions. Manual sync first is a recommendation, not an approved implementation. |
| #24 | `[US-024] Attempt a 14-day Strava sync on app open` | Update body from US-024. Keep automatic every-open sync unimplemented pending Eyup's trigger, rate-limit, caching, privacy, and retention decision. |
| #25 | `[US-025] Find matches for unmatched scheduled workouts` | No body change in this pass. Keep open and sequence after the approved import and matching foundations. |
| #26 | `[US-026] Confirm every activity match` | No body change in this pass. Keep open and preserve explicit rider confirmation. |
| #27 | `[US-027] Use head-unit reading or FIT upload as fallbacks` | Update body from US-027 and resequence after single-owner LAN security and deployment. Add `P1`. |
| #28 | `[US-028] Handle sync and import failures` | Update body from US-028 and resequence after single-owner LAN security and deployment. Preserve credential redaction and duplicate prevention. |
| #29 | `[US-029] Determine workout completion` | Keep the merged manual-status evidence from US-029. Add a comment linking the new LAN acceptance issue. Activity-matched completion, load calculation, and adaptation remain open. |
| #30 | `[US-030] Add session RPE` | Keep the merged manual-RPE evidence from US-030. Add a comment linking the new LAN acceptance issue. Load calculation and adaptation remain open. |
| #31 | `[US-031] Report pain` | Update body from US-031. Keep as a Gate B safety blocker and require pain-data retention and privacy review. |
| #32 | `[US-032] Report illness` | Update body from US-032. Keep as a Gate B safety blocker and require illness-data retention and privacy review. |
| #33 | `[US-033] Reschedule training` | Add the US-033 Gate B note. Keep rider confirmation and completed-activity preservation mandatory. |
| #34 | `[US-034] Review proposed plan adaptations` | Add the US-034 Gate B note. No proposed change may apply before rider confirmation. |
| #35 | `[US-035] Handle missed sessions without stacking` | Add the US-035 Gate B note. Do not invent missed-session numeric rules. |
| #36 | `[US-036] Retain plan history` | Update body from US-036. Record merged saved-plan history under #61; retention, audit detail, privacy, and Eyup acceptance remain open. Do not close in this pass. |
| #37 | `[US-037] Store the engine in separate files` | Currently closed through PR #69. Propose reopening only after Eyup approves that mutation because the prior closure comment required explicit approval. Do not delete it and do not reopen it in this pass. |
| #38 | `[US-038] Allow approved users to edit engine fields` | Leave deferred with `Later`. No current-scope expansion. |
| #39 | `[US-039] Validate and version engine rule sets` | Update body from US-039 with current validation/versioning evidence. Activation, rollback, audit, and approval remain open. Add `acceptance`. |
| #40 | `[US-040] Define engine-editing permissions` | Leave deferred with `Later`. No current-scope expansion. |
| #41 | `[US-041] Use the core workflows on web and desktop` | Update body from US-041. Make web/LAN the current milestone and record desktop priority as an open Eyup decision rather than deleting desktop history. |
| #42 | `[US-042] Protect rider data with baseline security controls` | Update body from US-042 and elevate to a P0 single-owner LAN release blocker. Add `P0`, `security`. |
| #43 | `[US-043] Manage privacy and data requests` | Update body from US-043 and elevate to a P0 single-owner LAN release blocker. Add `P0`, `acceptance`. |
| #44 | `[US-044] Register and document development stubs` | Update body from US-044. Require registration and release review for authentication/session and deployment stubs before implementation. |
| #45 | `[US-045] Enforce modular boundaries` | Update body from US-045. Extend the module map to authentication, reverse-proxy, storage, and deployment adapters while keeping the pure engine network- and auth-independent. Keep open. |

Closed implementation issues #58, #61, #63, #65, and #67 remain unchanged as history. Possible future closures of #21, #36, #37, or #45 require their remaining evidence and Eyup's explicit approval.

## 3. Exact evidence comments for #20, #21, and #22

### Proposed comment for #20

```text
PR #70 is merged at 699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b; final feature head: a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f. This supersedes the earlier 3553f45 evidence. PR #70 reports 382 Python/contract tests, 53 web tests, a successful web build, clean-wheel smoke with migrations 001-006, CI run 52532183997, and final exact-head review. These results were not rerun for the documentation-only PR. Live TrainAIR-initiated Karoo/Hammerhead OAuth, workout staging, playback, and approved production targets remain open. No live Hammerhead mutation was performed for this update. Keeping this issue open.
```

### Proposed comment for #21

```text
PR #70 is merged at 699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b; final feature head: a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f. Migration 006_karoo_export_retries.sql, explicit failed-only retry, preserved attempt history, and fail-closed handling for unknown/staged/in-flight outcomes are now in main. The supported exact synthetic_steady validation subset has implementation evidence; HR, cadence, distance, absolute-power, and non-steady conversions remain rejected pending decisions. PR #70 reports final CI run 52532183997 and exact-head review. This supersedes earlier 3553f45 comments and was not rerun for the documentation PR. Keeping this issue open until Eyup explicitly accepts the behavior.
```

### Proposed comment for #22

```text
PR #70 is merged at 699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b; final feature head: a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f. The device-independent adapter and contract/API evidence are merged, superseding earlier 3553f45 comments. A second independent adapter has not been demonstrated, and live Karoo acceptance remains open. Keeping this issue open.
```

## 4. New TrainAIR issue drafts

### Current issues

1. **Task / P0 / documentation: Complete requirements DOCX and pilot-readiness synchronization**  
   Body: Locally verify the requirements DOCX header/document-control discrepancy, correct it through a new controlled version if approved, and add the single-owner authenticated LAN option to `REAL_USER_PILOT_READINESS.md`, including B17 and Gates A/B/C. Acceptance: both complete documents are verified and updated or Eyup explicitly records a deferral; independent review is recorded; no runtime files change.

2. **Task / P0 / security: Define single-rider LAN architecture, owner-account model, and threat model**  
   Body: Define trust boundaries, owner bootstrap and recovery, session revocation, registration policy, LAN hostname/TLS, reverse proxy, storage, KarooMCP callbacks, release gates, rollback, and Later boundaries. Acceptance: Eyup approves the architecture and threat model before implementation; links #1, #2, #41, #42, and #43.

3. **Feature / P0 / security: Implement owner registration, sign-in/sign-out, recovery, and protected sessions**  
   Body: Implement the approved owner-account design with no anonymous data access, secure cookies, CSRF protection, session expiry/revocation, recovery, and authorization tests. Acceptance: owner can complete every account flow; anonymous and stale/revoked sessions fail closed; public registration behavior matches Eyup's decision; links #1 and #42.

4. **Task / P0 / deployment: Deploy TrainAIR behind an HTTPS reverse proxy in LXC/VM**  
   Body: Implement only the approved LAN design with LAN-only firewall, same-origin frontend/API, validated Host/Origin, no direct ports 4173/8787, coordinated KarooMCP HTTPS callbacks, secret handling, and rollback runbook. Acceptance: HTTPS and callback checks pass, direct ports are unreachable, local loopback defaults remain unchanged, no internet exposure occurs, and rollback is tested.

5. **Feature / P0: Replace synthetic runtime identity with production manual onboarding**  
   Body: Remove deployed `SYNTHETIC_RIDER`, Sam Example, and fixture-value dependence from production runtime while retaining clearly marked synthetic tests. Add reviewed manual onboarding and import-optional behavior. Acceptance: no synthetic identity is required or displayed as a real account; manual onboarding completes with contract-valid data; links #1 and #4.

6. **Task / P0 / security: Add encryption and tested backup, restore, retention, and deletion**  
   Body: Specify and implement the approved storage controls, key/secret handling, retention schedule, deletion behavior, and recovery procedure. Acceptance: encryption and access controls are verified; a fresh restore succeeds; retention and deletion are tested; no synthetic fixtures mix with real data; links #36, #42, and #43.

7. **Task / P1 / deployment: Add audit logging, monitoring, incident response, and support runbook**  
   Body: Add the approved security/export audit events, secret redaction, health monitoring, alert path, incident response, backup checks, rollback, and support ownership. Acceptance: audit and alert tests pass, secrets never appear in logs, and Eyup approves the support and incident runbook.

8. **Task / P0 / acceptance: Create the single-rider LAN release-acceptance checklist**  
   Body: Record Gate A and Gate B evidence separately, including owner access, production onboarding, security, privacy, backup/restore, support, qualified review, and rollback. Acceptance: every item has an owner and evidence link; real data and actionable plans receive separate explicit approvals; links #11, #15, #20, #39, #42, and #43.

### Later issues

9. **Feature / Later: Add multiple rider accounts and cross-rider authorization tests**  
   Body: Define tenancy, isolation, ownership, sharing, recovery, support access, and cross-rider privacy tests. Acceptance: Gate C approval and cross-rider tests pass before any multi-rider release; derives deferred criteria from #1, #2, and #41.

10. **Task / Later / security: Evaluate internet exposure and a public threat model**  
    Body: Assess public TLS, identity, abuse, rate limiting, monitoring, incident response, data transfers, and legal/privacy review. Acceptance: separate Gate C approval before any public endpoint; not part of the LAN pilot.

## 5. KarooMCP proposal, also unchanged for now

- **#17:** add a comment recording current `main` as `01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55`, superseding the issue body's older `30f2725…` review reference. Record that earlier live OAuth success does not prove current TrainAIR workout creation, FIT/HR import, playback, update/delete, or cleanup. Retain fresh LXC install/reboot/update/rollback, non-default settings, physical ARM64, exact HTTPS callback, live workout/FIT/HR/platform checks, and upstream submission as open acceptance work.
- **#26:** leave closed because FIT/HR implementation merged in PR #27, provided #17 explicitly retains live FIT/HR acceptance.
- Do not mutate KarooMCP issues or run live OAuth/Hammerhead tests in the TrainAIR documentation pass.

## 6. Decisions required before mutation

1. Approve or change the 8-week `raise_ftp`-only pilot recommendation versus the existing four goals and 8/12-week options.
2. Decide whether public registration closes after owner bootstrap.
3. Decide desktop sequencing behind web/LAN.
4. Decide Strava manual-sync-first scope and its terms, privacy, retention, and trigger rules.
5. Ratify merged PR #70 and decide whether #37 should be reopened pending explicit acceptance.
6. Approve the exact issue labels, comments, body replacements, and new issues in a separate mutation request.

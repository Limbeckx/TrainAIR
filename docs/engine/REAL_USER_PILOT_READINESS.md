# Real-user 8-week raise_ftp pilot readiness

**Status:** readiness plan for Eyup’s review. **No approval is claimed or
granted by this document, no production rule or actionable output is
activated, and no real rider or health data has been collected.** The local
single-rider prototype now includes SQLite persistence/version history, manual
session status/RPE, confirmed-placement draft generation, and an explicit
rider-confirmed KarooMCP staging adapter for one generated test-only draft
(live OAuth/Hammerhead acceptance still pending), but those are
prototype/test-only capabilities; every checklist item below remains
**unchecked/pending**. This document does not close issues or weaken any
safeguard.

## 1. Target pilot and recommendation

The smallest safe target is an **8-week `raise_ftp` plan for consenting adult
riders**, using the existing 8-week prototype slice only, with:

- one explicit rider-confirmed `plan_start_date` and day-level scheduling (no
  clock-time/hourly placement or timezone);
- structured onboarding/planning-request data only (no free-text availability
  notes);
- explicit rider review of every hard/soft conflict and every session outside
  its weekday target;
- only approved production rules, approved planned-session-duration
  provenance, approved FTP-assessment representation, and an approved
  resolved-slot engine contract;
- an actionable plan exposed only through an explicitly approved pilot
  actionability activation, never from synthetic/test-only output; and
- an approved support, safety-escalation, withdrawal, and deletion process.

**Current repository reality:** the local single-rider prototype has SQLite
persistence with numbered migrations (through migration 006), retained saved-plan
version history, manual session status/RPE for confirmed placements, and
confirmed-placement resolved-slot draft generation through `ValidatedEngine`.
Contract schemas/examples, rule schemas/fixtures, engine fixtures, and migrations
are packaged in the installed Python wheel under `trainair_resources`. These are
prototype capabilities only: generated drafts remain synthetic/test-only and
non-actionable; the pure engine's legacy path still ignores
`engine-input.availability` and schedules from fixed synthetic plan dates; the
production draft rule set is unresolved/blocked; application scheduling is
restricted to synthetic-only mechanics; runtime `ready_for_engine` is
intentionally unreachable; `AVAILABILITY_UNMAPPED` and `SAFETY_SCREENING_OPEN`
still block actionable output; actionability activation states are intentionally
empty; and no production authentication, hosted persistence, encryption or
retention approval, numeric training rules, or rider-facing
consent/conflict/safety flow is implemented. **The pilot cannot produce an
actionable plan today.**

### Recommended pilot shape

**Option A — moderated local pilot with minimal infrastructure** is the
recommended starting point for the smallest safe scope, **provided every
non-deferrable blocker below is resolved and the local containment conditions
are approved**:

- one consenting adult rider at a time;
- an operator-controlled local device/account with device encryption, screen
  lock, and no public network endpoint;
- dedicated local rider profile/data store per rider; no shared real-data
  fixtures, logs, or support exports;
- minimal durable local persistence for consent, screening/eligibility,
  planning request/reconfirmation, scheduling result/confirmations, approved
  plan, and withdrawal/deletion; and
- operator moderation limited to support/setup—**the rider must personally make
  consent, planning-request, conflict, and confirmation decisions**.

If the pilot requires remote access, cloud sync, simultaneous riders, shared
devices/profiles, or a public URL, it is no longer the minimal local pilot and
must meet the deployed-pilot requirements before real data is collected.

**Option B — deployed pilot with authentication and persistence** is the right
shape only if remote/multi-rider access is required or after the local pilot is
approved for expansion. It adds authentication/account recovery, full
rider-isolation and authorization design, durable hosted persistence, backup/
restore, monitoring, deployment security, and operational support before real
data collection.

### Comparison

| Dimension | A. Moderated local pilot (minimal infrastructure) | B. Deployed pilot (authentication + persistence) |
|---|---|---|
| Rider access | One rider at a time on an operator-controlled local device | Remote/multi-rider access through a deployed application |
| Infrastructure | Local device/local process; minimal encrypted local store; no public endpoint | Hosted frontend/API/storage, network security, monitoring, backups |
| Authentication | Local OS/device access control and approved operator procedure; production account system may be deferred, but only under local containment | Approved authentication, session/account recovery, access logging, and security review required before real data |
| Rider isolation | Dedicated local profile/data store per rider; no shared real-data artifacts | Enforced tenant/rider isolation across API, storage, logs, support access, and exports |
| Persistence | Minimal durable local state and deletion/withdrawal procedure; production DB/HA deferred | Approved encrypted database, backup/restore, retention, deletion, and operational monitoring |
| Real-data privacy | Minimal structured data, no notes; local data minimisation and approved deletion | Same privacy baseline plus hosting/processor/transfer/security review as applicable |
| Frontend | Minimal moderated local flow for consent/safety/request/conflicts/plan; polished public UI deferred | Full deployed rider/operator flows, account management, and operational UI |
| Main advantage | Smallest attack surface and fewest infrastructure dependencies | Scalable, remote, multi-rider operation |
| Main risk if under-specified | Shared-device leakage, unapproved local storage/support access, accidental network exposure | Larger privacy/security surface and more ways to expose real rider data |
| Verdict | **Recommended first pilot shape**, subject to all non-deferrable blockers and local containment approval | Required if remote/multi-rider/hosted access is in scope or before expansion |

### Explicit pilot scope and deferrals

The pilot charter must explicitly list both in-scope items and deferrals. The
following are **candidate explicit deferrals only if Eyup records them in the
approved charter**; they are not silently omitted:

- free-text availability notes collection (pilot collects structured fields
  only; privacy approval still covers structured data);
- public deployment, production account system/account recovery, production
  database/HA/backups, remote access, and multi-tenant production isolation
  (only while the local single-rider containment holds);
- Strava/Karoo/device sync, FIT/ZWO export, sharing/roles, mobile clients,
  billing, analytics/helpdesk integrations, and public marketing;
- goals other than 8-week `raise_ftp`, 12-week plans, recurring/timed blocks,
  weather automation and advanced feasibility
  or automated FTP prediction;
- automatic plan mutation/adaptation and approved-plan overwrites;
- independent full accessibility certification/audit (the baseline
  accessibility criteria in B14 cannot be deferred); and
- production-scale monitoring/operations beyond the pilot support runbook.

## 2. Blocker register

Every item below is a blocker unless explicitly marked deferrable. Owners are
**roles to be named and evidenced**; no approval or named external reviewer is
claimed here. Acceptance criteria are the minimum evidence Eyup and the named
owners must review before the corresponding gate.

### B01 — Production numeric training rules and rule-set activation

- **Owner:** Product owner (Eyup) with a named qualified cycling/exercise-science
  reviewer and engineering owner.
- **Required evidence or approval:** documented evaluation and approval of the
  production `raise_ftp` 8-week numeric rules (including
  `weekly_progression_percent`, `recovery_week`, `interval_dose`,
  `session_duration_minutes`, `long_ride_progression`), session families/variants,
  target power ranges, and zone policy; a production rule-set version with
  canonical `content_hash`; and an approved production-validation/activation
  state (the current draft is unresolved, `activation: blocked`, and the active
  rule schema only defines `blocked`/`test_only` activation).
- **Acceptance criteria:** the pilot rule set has no unresolved required rule or
  external-validation blocker for the `raise_ftp` slice; all numeric values and
  metadata are traceable to named review/approval evidence; the production draft
  is not used as-is; test-only fixture values (including 45 minutes and test
  zone ranges) are never used for riders; rule-set schema/engine/actionability
  tests pass with the approved production state.
- **Dependencies:** B02, B03, B04, B11, B12, B15; rule-schema and engine-rule-set
  contract changes reviewed separately if a production activation state is
  added.
- **Can it be explicitly deferred from pilot scope?** **No.** An actionable
  training plan requires approved production rules.

### B02 — Planned-session duration provenance

- **Owner:** Engineering owner with rules reviewer/product owner.
- **Required evidence or approval:** an approved production planned-session
  duration source bound to an approved rule-set ID/version/content hash and
  approval status, with structured provenance in the active scheduling-result
  contract; verification that rule content hash and duration values match the
  loaded rule content.
- **Acceptance criteria:** scheduling fails closed (no slots/sessions/workouts/
  plan/actionable output) for missing, unapproved, unresolved, non-positive, or
  non-finite durations; no free-text `duration_source`; every candidate/planned
  slot carries matching rule-set ID/version/content hash, approval status, and
  confirmed duration-rule status; runtime production scheduling no longer blocks
  only because of test-only/unapproved duration handling; regression tests cover
  all failure modes and huge/non-finite numeric values.
- **Dependencies:** B01, B11, B12, B15.
- **Can it be explicitly deferred from pilot scope?** **No.** Duration is
  required before a single dated session can be planned safely.

### B03 — Feasibility decision

- **Owner:** Product owner (Eyup) with a named qualified cycling reviewer and
  engineering owner.
- **Required evidence or approval:** an explicit written pilot-scope feasibility
  definition (what constraints/planning conditions make the 8-week plan feasible,
  how infeasible requests are shown to the rider, and what is deliberately out
  of scope); no invented numeric thresholds in code or docs before approval.
- **Acceptance criteria:** `FEASIBILITY_OPEN` is resolved for pilot-scope plans
  with an approved, tested rule; infeasible or unresolved cases fail closed and
  ask the rider rather than silently shortening/moving/omitting sessions;
  advanced load/performance modelling is explicitly excluded if not approved.
- **Dependencies:** B01, B02, B11, B12, B13.
- **Can it be explicitly deferred from pilot scope?** **No for the baseline
  pilot decision**; advanced feasibility modelling may be explicitly deferred.

### B04 — Start and week-8 FTP assessment protocols

- **Owner:** Named qualified cycling/exercise-science reviewer with product
  owner and engineering owner; safety reviewer input for rider instructions.
- **Required evidence or approval:** qualified external-validation review of the
  start and week-8 FTP assessment placeholders, including approved protocol,
  dosing/effort guidance, safety warnings, contraindication/escalation handling,
  and rider-facing wording; approved representation in the production rule set
  and output; confirmation that protocols remain external-validation
  placeholders unless explicitly approved.
- **Acceptance criteria:** start and week-8 assessment placeholders are
  represented without inventing protocols/durations; they count toward
  `max_sessions_per_week` per AV-07; no `ASSESSMENT_EXTERNAL_VALIDATION` blocker
  remains for the approved pilot plans; no assessment overwrites FTP
  automatically; approved wording and safety review are recorded.
- **Dependencies:** B01, B05, B07, B11, B12, B13, B15.
- **Can it be explicitly deferred from pilot scope?** **No** for the approved
  8-week pilot protocol; automated FTP prediction, additional retests, and
  adaptive assessment dosing may be explicitly deferred.

### B05 — Safety screening and clinical clearance

- **Owner:** Named qualified clinical/safety reviewer with privacy/legal
  reviewer and product owner.
- **Required evidence or approval:** approved screening questions, outcomes,
  exclusion criteria, escalation pathway, and rider communication; mapping/
  representation for `safety_restrictions`; explicit confirmation that adult
  confirmation is eligibility only, not clinical clearance; incident/escalation
  procedure.
- **Acceptance criteria:** every real rider is screened **before** real data is
  collected or a plan is generated; positive/uncertain screens are excluded or
  escalated per the approved pathway; no clinical wording or outcomes are
  invented in engineering/docs; safety data collection/storage is covered by
  B06/B07; safety reviewer sign-off is recorded before Gate A.
- **Dependencies:** B06, B07, B16; B04 for assessment safety instructions.
  **B05, B16, and B07 are co-design items and must be resolved jointly**:
  screening/clearance, support/escalation, and consent/withdrawal wording
  constrain one another and are not a strictly ordered dependency chain.
- **Can it be explicitly deferred from pilot scope?** **No.** Real riders cannot
  be enrolled without approved screening/clearance and escalation.

### B06 — Privacy, data handling, retention, and availability notes

- **Owner:** Named privacy/data-protection/legal reviewer with engineering
  owner and product owner.
- **Required evidence or approval:** privacy assessment/data map, approved
  privacy notice, minimal data collection list (structured fields only for this
  pilot), retention/encryption/access/support-access/deletion procedures
  appropriate to the pilot location and architecture; explicit decision to
  exclude free-text availability notes from pilot collection or, if collected,
  approved handling that keeps notes rider-only and out of requests/results/
  engine input/hashes.
- **Acceptance criteria:** no real data is collected before approval; only the
  minimum structured fields needed for the pilot are collected; notes are
  absent from the pilot (recommended) or covered by approved retention/
  encryption/support/deletion; withdrawal/deletion and support-access log
  procedures are tested; logs/exports/support views do not leak notes or
  cross-rider data.
- **Dependencies:** B07, B08, B09, B10, B16; B17 if deployed.
- **Can it be explicitly deferred from pilot scope?** **No for the structured
  data actually collected.** Free-text notes collection and its retention/
  support workflow may be explicitly deferred **only by excluding notes from the
  pilot**, not by leaving them ungoverned.

### B07 — Informed consent, withdrawal, and deletion

- **Owner:** Product owner (Eyup) with privacy/legal reviewer and pilot
  operations lead.
- **Required evidence or approval:** approved consent text/version covering
  pilot purpose, data collected/used/retained, who can access it, voluntary
  participation, withdrawal/deletion, no medical-clearance claim, risks/
  limitations, support contacts, and escalation; approved record-keeping method
  for consent version/timestamp.
- **Acceptance criteria:** every real rider explicitly consents before any real
  data is collected; consent version/timestamp is durably recorded; withdrawal
  and deletion are available and tested; no rider is defaulted into consent;
  rider can stop participation without penalty; consent/withdrawal records are
  accessible only to authorized pilot roles.
- **Dependencies:** B05, B06, B09, B10, B16. **B05, B16, and B07 are co-design
  items and must be resolved jointly**; consent/withdrawal wording, screening,
  and support/escalation are not a strictly ordered dependency chain.
- **Can it be explicitly deferred from pilot scope?** **No.**

### B08 — Authentication, access control, and operator accounts

- **Owner:** Named security/infrastructure owner with engineering owner and
  product owner.
- **Required evidence or approval:** for Option A, approved local device/OS
  account, screen-lock/encryption, operator access procedure, and prohibition
  on shared real-data credentials; for Option B, an approved authentication
  design/provider, session and account-recovery rules, secure secret handling,
  access logging, and security review before real data.
- **Acceptance criteria:** only the consenting rider and authorized pilot
  operator can access real data; no shared borrower/operator passwords; no real
  data in URLs/logs/fixtures; access can be revoked; recovery/expiry behavior is
  approved; Option A containment is documented and audited before Gate A.
- **Dependencies:** B09, B10, B16; B17 for deployed.
- **Can it be explicitly deferred from pilot scope?** **Yes only for Option A’s
  production account system** under approved single-rider local device/operator
  containment; **No for Option B** or any remote/multi-rider access.

### B09 — Rider isolation and authorization

- **Owner:** Engineering owner with security/privacy reviewers.
- **Required evidence or approval:** approved data ownership/isolation design,
  unique rider identifiers and dedicated profiles/stores, role/operator access
  boundaries, export/support/log separation, and tests showing no cross-rider
  visibility; confirmation that `rider_id` ownership is not treated as complete
  authorization.
- **Acceptance criteria:** one rider’s data cannot be read, overwritten, or
  exported through another rider’s session/profile/support path; operator
  support access is explicit, minimal, logged, and revocable; synthetic
  fixtures/tests never mix with real data; isolation test evidence is reviewed
  at Gate A (local containment) and Gate B/C as applicable.
- **Dependencies:** B08, B10, B13, B16.
- **Can it be explicitly deferred from pilot scope?** **No for isolation
  containment. Full production multi-tenant isolation may be deferred only
  while the approved single-rider local containment is maintained.**

### B10 — Persistence, durable pilot state, backup, and deletion

- **Owner:** Engineering owner with privacy/security reviewers.
- **Required evidence or approval:** approved storage design for the pilot
  shape: minimal encrypted local storage (Option A) or approved encrypted
  hosted database with backup/restore/retention/deletion (Option B); explicit
  retention/deletion procedure and recovery plan; confirmation that storage
  survives an 8-week pilot without losing consent/confirmation/plan records.
- **Acceptance criteria:** consent, screening/eligibility, planning
  request/reconfirmation, scheduling result/confirmations, approved plan, and
  withdrawal/deletion records are durable and recoverable as required; data is
  encrypted/access-controlled per approval; deletion/withdrawal is tested;
  storage holds no synthetic test fixtures or unrelated rider data; Option A
  has no hidden cloud sync or public endpoint.
- **Dependencies:** B06, B08, B09, B16; B17 for deployed.
- **Can it be explicitly deferred from pilot scope?** **No for minimal durable
  pilot state.** Production database, HA, managed backup tooling, and hosted
  operations may be explicitly deferred only for Option A.

### B11 — Resolved-slot engine-input/output contract and pure-engine integration

- **Owner:** Engineering owner/architecture reviewer with product owner.
- **Required evidence or approval:** a separately reviewed/approved versioned
  resolved-slot contract (with final schema ID/version/examples/tests) that
  carries an immutable resolved schedule from the scheduling boundary into the
  pure engine; approved engine/rule contract changes and migration/
  reconfirmation behavior; verification that no approved plan is mutated or
  post-processed.
- **Acceptance criteria:** the pure engine can generate from approved rules plus
  immutable resolved slots for the 8-week `raise_ftp` slice instead of fixed
  synthetic plan dates; missing/duplicate/inconsistent slots fail closed;
  availability, blocked dates, long-ride day, cap, assessment
  placeholders, and durations are reflected in the resolved input; deterministic
  tests/fresh-process equality and schema validation pass; existing
  `engine-input`/`engine-output` behavior is not weakened for non-pilot paths;
  `ready_for_engine` remains correctly gated until this contract is approved.
- **Dependencies:** B01, B02, B03, B04, B12, B15.
- **Can it be explicitly deferred from pilot scope?** **No.** Without this
  contract the current engine cannot honor availability and cannot produce a
  pilot-approved dated plan.

### B12 — Production scheduling and conflict-resolution activation

- **Owner:** Engineering owner with product owner, frontend owner, and
  accessibility reviewer.
- **Required evidence or approval:** an approved production path using the
  active `planning-request` 0.4.0 and `scheduling-result` 0.2.0 contracts with
  approved production durations/rules; approved conflict presentation and
  confirmation workflow; verified no synthetic/test-only route is used for real
  riders; activation/rollback decision for the pilot scope.
- **Acceptance criteria:** hard conflicts block scheduling and ask the rider to
  adjust; competing soft alternatives are shown without silent ranking or
  selection; every session outside its weekday target requires explicit
  timestamped rider confirmation; overlapping outside-target and too-short
  window produces one deterministic conflict with one rider action; blocked
  results expose no planned slots; unresolved/pending/declined confirmations
  prevent `ready_for_engine`; no silent move/resize/drop; raw notes excluded;
  all conflict kinds and failure modes pass integration tests.
- **Dependencies:** B01, B02, B04, B11, B13, B14, B15. **B12 and B13 are a
  co-design pair and must be resolved together**: the production
  scheduling/result conflict semantics and the rider-facing conflict/
  confirmation flow constrain one another and are not a strictly ordered
  dependency chain.
- **Can it be explicitly deferred from pilot scope?** **No.** The pilot cannot
  safely resolve availability conflicts without the production conflict path;
  conflict-free enrollment can simplify the cohort but cannot remove the
  fail-closed handling requirement.

### B13 — Frontend integration for the real-rider flow

- **Owner:** Frontend/design owner with product owner and accessibility
  reviewer.
- **Required evidence or approval:** approved minimal pilot UI/flow for the
  chosen pilot shape covering consent, screening/eligibility, rider-confirmed
  plan start, structured planning request/reconfirmation,
  conflict alternatives and explicit rider decisions, clear fail-closed errors,
  plan view with assessment/safety/actionability status, and withdrawal/
  deletion; contract-backed tests and walkthrough evidence.
- **Acceptance criteria:** the rider—not the operator—explicitly records
  consent, request, conflict/alternative decisions, and confirmations with
  timestamps; no hidden auto-selection or inaccessible dead ends; synthetic/
  test-only plans are never displayed as actionable; UI uses active contract
  validation and displays blocked reasons/support contact; local/pilot flow is
  tested on the supported client before Gate A/B.
- **Dependencies:** B05, B06, B07, B10, B11, B12, B14, B15, B16. **B12 and B13
  are a co-design pair and must be resolved together**: the rider-facing
  conflict/confirmation flow and the production scheduling/result semantics
  constrain one another and are not a strictly ordered dependency chain.
- **Can it be explicitly deferred from pilot scope?** **No for the minimal
  rider-facing flow.** Polished public UI, account administration, mobile
  clients, and marketing pages may be explicitly deferred.

### B14 — Accessibility baseline

- **Owner:** Product owner (Eyup) with frontend/design owner and named
  accessibility reviewer.
- **Required evidence or approval:** an agreed accessibility baseline and
  acceptance checklist for the pilot client, covering keyboard navigation/focus
  order, visible focus, labels/accessible names, contrast, zoom/reflow, error
  and safety/conflict announcements, and screen-reader usability for the
  consent/safety/planning/conflict/plan flows; review/test evidence.
- **Acceptance criteria:** no blocking accessibility defect in the required
  rider flows; all actions possible without pointer-only interaction; critical
  safety/conflict/error messages are announced and readable; known limitations
  are recorded and accepted by Eyup for the pilot; no claim of formal WCAG
  conformance is made unless separately reviewed.
- **Dependencies:** B13; B07/B05 wording for consent/safety.
- **Can it be explicitly deferred from pilot scope?** **No for the baseline.**
  Independent full conformance certification/audit may be explicitly deferred
  until expansion, with limitations recorded.

### B15 — Actionability activation for the pilot

- **Owner:** Product owner (Eyup) with engineering owner, qualified rules/
  clinical reviewer, privacy/security reviewer, and pilot operations lead.
- **Required evidence or approval:** an explicit reviewed pilot actionability
  activation decision naming the pilot rule-set version/hash, rider cohort,
  approved duration/assessment/feasibility states, resolved-slot contract,
  cleared diagnostics, and rollback/stop conditions; evidence that
  `APPROVED_RULE_VALIDATION_STATES`/`APPROVED_PRODUCTION_ACTIVATION_STATES` and
  any pilot activation allowlist are deliberately changed only by reviewed
  code/contract work—not by weakening existing blockers; audit/rollback test.
- **Acceptance criteria:** only plans satisfying approved rules, approved
  durations, resolved slots, approved assessments, no unresolved/open/
  external-validation diagnostics, explicit required rider confirmations with
  timestamps, and non-synthetic/non-test-only provenance are actionable;
  synthetic/test-only output remains never actionable; all existing blocks
  remain default for non-pilot paths; activation is limited to the approved
  pilot cohort and can be stopped/rolled back; evidence is recorded before
  Gate B.
- **Dependencies:** B01–B14, B16.
- **Can it be explicitly deferred from pilot scope?** **No.** Without explicit
  activation there is no actionable plan; the current empty approved-state
  lists are the safeguard working as designed.

### B16 — Pilot support, incident response, and stop criteria

- **Owner:** Pilot operations lead with clinical/safety reviewer, privacy/
  security owner, and product owner.
- **Required evidence or approval:** approved pilot support runbook with named
  contact/response channel, issue triage/severity definitions, safety and data
  incident escalation, withdrawal/deletion handling, support-access approval
  and logging, and agreed stop-pilot criteria; rider-facing support information.
- **Acceptance criteria:** riders know how to reach support and how to stop/
  withdraw; safety concerns reach the named clinical pathway; data incidents
  and access requests are logged and handled; stop criteria and rollback
  procedure are agreed before Gate A; support evidence is reviewed before Gate
  C.
- **Dependencies:** B05, B06, B07, B08, B09, B10, B15. **B05, B16, and B07 are
  co-design items and must be resolved jointly**; support/escalation, screening/
  clearance, and consent/withdrawal are not a strictly ordered dependency chain.
- **Can it be explicitly deferred from pilot scope?** **No for baseline support/
  escalation/stop criteria.** Helpdesk integrations, analytics, and
  production-scale on-call tooling may be explicitly deferred.

### B17 — Deployed operations, hosting, and monitoring (Option B only)

- **Owner:** Security/infrastructure owner with privacy/legal reviewer and
  engineering owner.
- **Required evidence or approval:** approved hosting/data-location/processor
  review, network/TLS/secret management, monitoring/alerting/backup/restore
  plan, vulnerability/dependency review, incident response, and deployed
  privacy/security sign-off.
- **Acceptance criteria:** deployed service is encrypted/access-controlled,
  monitored, backed up/restorable, and tested for rider isolation; no public
  exposure before approval; operational rollback/disable path is documented.
- **Dependencies:** B06, B08, B09, B10, B16; applies only to Option B or any
  remote/multi-rider expansion.
- **Can it be explicitly deferred from pilot scope?** **Yes for Option A only**
  while it remains strictly local/single-rider; **No for Option B.**

## 3. Sequenced go/no-go checklist

Approvals in one gate do not imply approvals in later gates. No real data before
Gate A; no actionable plan before Gate B; no expansion before Gate C.

Gate item IDs use `GA-`, `GB-`, and `GC-` prefixes so they cannot be confused
with blocker IDs `B01`–`B17`. Blocker `Dependencies` on the cards above identify
design/evidence links, not a strictly ordered chain: **B12 and B13 are a
co-design pair and must be resolved together**, and **B05, B16, and B07 are
co-design items that must be resolved jointly**. Every gate item's blocker
mapping is explicit in the item text and in the gate-to-blocker map below.

### Gate A — Approval needed before collecting any real rider data

- [ ] **GA-01. Pilot charter and scope approved** by Eyup, with pilot shape (A or
  B) and explicit in-scope/deferred list recorded; no unapproved feature or data
  collection assumed (governance prerequisite across B01–B17; no single blocker
  ID).
- [ ] **GA-02. Named owners and reviewers appointed** for product, engineering,
  qualified cycling/rules review, clinical/safety, privacy/legal, accessibility,
  security/infrastructure (if applicable), and pilot operations; responsibilities
  and sign-off records agreed (governance prerequisite across B01–B17; no single
  blocker ID).
- [ ] **GA-03. Safety screening and clearance pathway approved (B05)** before any
  rider is enrolled; adult confirmation is not treated as clinical clearance.
- [ ] **GA-04. Privacy/data handling and notes exclusion approved (B06):**
  privacy assessment/data map/notice, minimal structured data list, retention/
  encryption/access/deletion procedures, and explicit no-notes pilot decision.
- [ ] **GA-05. Consent/withdrawal/deletion process approved (B07)** with versioned
  consent text and durable consent record.
- [ ] **GA-06. Access/isolation/containment approved (B08/B09):** Option A local
  device/account/single-rider containment or Option B authentication and
  isolation design; no shared real-data credentials; support access limited and
  logged.
- [ ] **GA-07. Minimal durable pilot storage and deletion/restore procedure
  approved (B10)** for the chosen pilot shape; no hidden cloud sync/public
  endpoint for Option A.
- [ ] **GA-08. Pilot support, safety/data incident escalation, withdrawal
  handling, and stop criteria approved (B16).**
- [ ] **GA-09. Pilot frontend/consent/safety/planning flow ready for supervised
  synthetic verification (B13/B14)** before switching to real data; operator
  cannot decide for the rider.
- [ ] **GA-10. Go decision recorded** by Eyup and required privacy/safety/security
  owners; if any item fails, fail closed: collect no real data (governance gate
  for all GA items; no blocker ID waived).

### Gate B — Approval needed before generating an actionable plan for a real rider

- [ ] **GB-01. Production numeric rules approved and activated for the pilot
  slice (B01)** with named qualified review evidence and approved rule-set
  version/content hash.
- [ ] **GB-02. Planned-duration provenance approved and verified (B02)** with no
  test-only/unapproved/missing/non-finite/non-positive fallback.
- [ ] **GB-03. Baseline feasibility decision approved and tested (B03);**
  unresolved cases remain blocked.
- [ ] **GB-04. Start and week-8 FTP assessment protocols externally validated and
  approved (B04)**, counting toward the weekly cap without invented protocols/
  durations.
- [ ] **GB-05. Resolved-slot engine-input/output contract approved (B11)** and
  pure engine integration/test evidence accepted; no fixed synthetic dates in the
  pilot path.
- [ ] **GB-06. Production scheduling/conflict resolution path approved and tested
  (B12)** with explicit rider confirmation, no silent ranking/move/resize, and
  fail-closed overlap/blocked behavior.
- [ ] **GB-07. Minimal rider-facing frontend integrated and tested against the
  active contracts (B13)** with consent/safety/conflicts/confirmations/plan and
  blocked/diagnostic states.
- [ ] **GB-08. Accessibility baseline evidence accepted (B14)** with no blocking
  defect in required flows; limitations recorded.
- [ ] **GB-09. Actionability activation decision approved for the pilot scope
  (B15)** with rollback/stop conditions, cleared blocking diagnostics, and
  synthetic/test-only output still non-actionable.
- [ ] **GB-10. Pre-plan verification:** schema/example/contract tests, deterministic
  fresh-process tests, conflict/result invariant tests, synthetic quarantine
  tests, safety/privacy checks, and dry-run review pass; if any blocker remains,
  **do not generate or expose an actionable plan** (verification gate for
  B01–B15; no blocker ID waived).
- [ ] **GB-11. Go decision recorded** by Eyup and required clinical/rules/security/
  privacy/engineering owners for the specific rider plan and rules version (go
  decision for all B01–B15; no blocker ID waived).

### Gate C — Approval needed before expanding beyond the pilot

- [ ] **GC-01. Pilot results and safety review complete:** approved post-pilot
  report covering incidents, safety escalations, rider feedback, adherence,
  blocked/unresolved cases, withdrawals/deletions, and whether the 8-week
  `raise_ftp` slice behaved as reviewed (pilot evidence for B01–B17 as
  applicable; no blocker ID waived).
- [ ] **GC-02. Rules/assessment external validation refreshed** and any revisions
  reviewed/approved; no unresolved numeric, assessment, feasibility, or clinical
  issue for expanded scope (B01, B03, B04).
- [ ] **GC-03. Privacy, consent, retention/deletion audit complete**, including
  support-access/deletion evidence and any required updates for expanded data/
  audience (B06, B07).
- [ ] **GC-04. Security/isolation review complete** for expanded access; if
  remote/multi-rider/hosted, complete Option B authentication, persistence,
  monitoring, backup/restore, and incident-response approvals (B08, B09, B10,
  B17).
- [ ] **GC-05. Accessibility review/audit expanded** beyond the pilot baseline;
  known limitations accepted or fixed; no unapproved conformance claim (B14).
- [ ] **GC-06. Operations/support evidence:** support load, escalation outcomes,
  rollback readiness, and stop/restart criteria reviewed (B16).
- [ ] **GC-07. Product decision approved** for any additional goals/durations,
  travel/history, notes collection, integrations, sharing/roles, or plan
  mutation; these remain unapproved until reviewed (scope-change governance;
  does not waive B01–B17).
- [ ] **GC-08. Explicit expansion go decision recorded** by Eyup and required
  clinical/rules/privacy/security/accessibility/operations owners; otherwise
  remain within the approved pilot scope or stop (expansion go decision covering
  all applicable B01–B17).

### Gate-to-blocker reference map

| Gate item | Blocker reference(s) |
|---|---|
| GA-01 | Governance prerequisite across B01–B17; no single blocker ID |
| GA-02 | Governance prerequisite across B01–B17; no single blocker ID |
| GA-03 | B05 |
| GA-04 | B06 |
| GA-05 | B07 |
| GA-06 | B08, B09 |
| GA-07 | B10 |
| GA-08 | B16 |
| GA-09 | B13, B14 |
| GA-10 | Governance gate for all GA items; no blocker ID waived |
| GB-01 | B01 |
| GB-02 | B02 |
| GB-03 | B03 |
| GB-04 | B04 |
| GB-05 | B11 |
| GB-06 | B12 |
| GB-07 | B13 |
| GB-08 | B14 |
| GB-09 | B15 |
| GB-10 | B01–B15 verification gate; no blocker ID waived |
| GB-11 | All B01–B15; no blocker ID waived |
| GC-01 | B01–B17 as applicable; no blocker ID waived |
| GC-02 | B01, B03, B04 |
| GC-03 | B06, B07 |
| GC-04 | B08, B09, B10, B17 |
| GC-05 | B14 |
| GC-06 | B16 |
| GC-07 | Scope-change governance; does not waive B01–B17 |
| GC-08 | All applicable B01–B17 |

## 4. Approval status and non-claims

- This document proposes sequencing and evidence requirements only; it **does
  not grant Gate A, B, or C approval**, does not approve any production numeric
  training rule, assessment protocol, clinical wording, privacy/legal position,
  authentication provider, database, or UI implementation, and does not claim
  that external validation has occurred.
- Existing active application contracts (`planning-request` 0.4.0, `engine-input` 0.3.0-draft,
  `scheduling-result` 0.2.0, `saved-plan` 0.1.0, `plan-version` 0.1.0, `session-feedback` 0.1.0)
  and synthetic-only scheduling/draft-generation mechanics remain as merged; no new production
  numeric rule, actionable output, actionability activation, or real rider data is approved by
  this readiness document.
- Any future implementation that resolves a blocker must be reviewed separately
  with its own tests/evidence and must preserve all existing fail-closed
  safeguards.

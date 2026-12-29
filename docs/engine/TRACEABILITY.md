# Engine traceability

Sources reviewed: `docs/requirements/Single_Rider_LAN_Supplement.md`, the unchanged historical `docs/user-stories/Cycling_Training_App_User_Stories_v1.md`, current individual story files, and the listed data contracts. `docs/requirements/Cycling_Training_App_Requirements_v2.docx` is referenced for follow-up but was not independently extracted during this pass.

Requirements source status at this synchronization: existing repository documentation records `Cycling_Training_App_Requirements_v2.docx` as **Version 2.5 working draft, dated 27 December 2026** in its header, with sections 8.4 (saved plans/resume/version history), 8.5 (manual session status/RPE), and 8.6 (draft generation from confirmed placements), while its document-control table stops at version 2.4 as “Current working draft”. The DOCX was not independently extracted during this documentation pass, so those details and the discrepancy remain open for local binary verification and correction.

Contract inventory at this synchronization: **18 schema files** exist under `docs/contracts/`: 14 are loaded in the runtime validator registry `trainair_contracts.CONTRACTS` (`onboarding-submission`, `goal`, `engine-input`, `engine-output`, `engine-rule-set`, `training-session`, `structured-workout`, `rider-feedback`, `plan-change-proposal`, `planning-request`, `scheduling-result`, `saved-plan`, `plan-version`, `session-feedback`), and 4 draft-only schemas are contract-test/schema files not loaded in that runtime registry (`activity`, `activity-match`, `completion-assessment`, `rider`). Current versions: `engine-input` `0.3.0-draft`; `planning-request` `0.4.0`; `scheduling-result` `0.2.0`; `saved-plan`, `plan-version`, and `session-feedback` `0.1.0`; the remaining draft schemas `0.1.0-draft`.

| Source | Stories or issues | Expected evidence |
|---|---|---|
| Current single-owner LAN scope | US-001, US-002, US-004, US-011, US-041 through US-045; #1, #2, #4, #11, #41 through #45 | `Single_Rider_LAN_Supplement.md`, owner account and recovery, HTTPS reverse proxy, production onboarding, encryption/backup/retention/deletion, operations, and Gates A/B/C; implementation remains open |
| D03, D04, Section 6 | US-012, US-015; #12, #15 | Raise-FTP input, 8-week prototype boundary, FTP metadata and open feasibility behavior |
| D05, D06 | US-012, US-037; #12, #37 | Deterministic interface and separate rule files |
| NFR-ENG-01 | US-037, US-039; #37, #39 | Rule validation, semantic version and canonical content hash |
| NFR-MOD-01 | US-045; #45 | Explicit module boundaries and independent tests |
| D03, D12, Section 7 | US-004, US-008, US-009, US-010, US-011; #4, #8, #9, #10, #11 | `src/trainair_onboarding.py` maps confirmed submissions through contracts; field mapping, diagnostics, availability/safety open points and synthetic integration proof in `ONBOARDING_INTEGRATION.md` |
| D05, D06 | US-012; #12 | Confirmed submission -> `engine-input` schema validation -> `ValidatedEngine`; production draft blocked, test-only fixture generated only in synthetic tests |
| D03, D12, Section 7 | US-009, US-010, US-011; #8, #9, #10, #11 | Actionability safeguard classifies all mapping diagnostics; availability/safety/unknown-field open diagnostics block actionable output; test-only generated output withheld from application result |
| NFR-MOD-01 | US-045; #45 | Review findings and issue #37/#45 closure recommendations in `REVIEW_PR51.md`; actionability module outside engine/contracts; availability decision record in `AVAILABILITY_DECISIONS.md`; PR #54 design approved/merged at `fcf7cb9` with active application scheduling contracts and synthetic-only mechanics |
| D03, D12, Section 7 | US-004, US-010; #4, #10 | PR #54 design approved/merged at `fcf7cb9`; Eyup availability decisions recorded in `AVAILABILITY_DECISIONS.md`; active `planning-request` 0.4.0, `engine-input` 0.3.0-draft, and `scheduling-result` 0.2.0 contracts with synthetic-only application mechanics in `trainair_scheduling.py`; structured-experience profiles are documented in `docs/engine/STRUCTURED_EXPERIENCE.md`; no production weekly-to-dated engine integration implemented |
| NFR-STUB-01 | US-044; #44 | Complete stub register; SQLiteSingleRiderStore registered as local single-rider prototype persistence (migrations 001-006, including append-only draft generations, Karoo export attempts and explicit failed-retry history), not production storage; KarooMCP adapter registered as non-production external integration with live acceptance pending |
| Packaging / clean-install reproducibility | PR #68 (issue #67), PR #70; reported packaging evidence | PR #68 final reviewed head `0df7951f42414c908b9b5342d728bf5edd97b2e148498fa91f587a24010fd2e7`, merge `ccc88531df4c904d6739bd9ea6971d5bab8c1c9e004413e92ac89850fa9019d5`, originally packaged migrations 001-004. PR #70 final feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`, merge `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, extended the packaged set through `006_karoo_export_retries.sql`; PR #70 body reports clean-wheel smoke with migrations 001-006 and CI run 52532183997 success |
| D10, Section 12 | US-036, US-041; issue #61 | Saved-plan 0.1.0 and plan-version 0.1.0 contracts; SQLite adapter outside pure engine; single-rider local mode with application-assigned IDs/timestamps, retained version history (current version mutable for decisions until superseded; earlier versions immutable/read-only), change-reason adjustments and notes exclusion; see `SAVED_PLANS.md` |
| D04, D10, Section 8.6 | Issue #65 | Draft generation from confirmed calendar placements: `engine-input` 0.3.0-draft resolved_slots/planning_reference; server-side builder reuses confirmed-placement/session identity; ValidatedEngine-only runtime generation; deterministic session IDs; fail-closed template diagnostics; draft/test-only non-actionable output; migration 004 append-only generations; POST generate expected-revision/409; `latest_generation` stale after decisions but not feedback; new-version regeneration and read-only history; calendar UI states/workouts; see `DRAFT_GENERATION.md` |
| D04, D10, Section 8.5 | US-029, US-030; issue #63 | `session-feedback` 0.1.0 contract; migration 003 `session_feedback` table with version/session identity uniqueness and foreign keys; current-version endpoint with optimistic revision checks; weekly status/RPE controls and weekly confirmed-placement counts; no load/adaptation/activity matching; manual rider-reported status (not completion-assessment); see `MANUAL_SESSION_FEEDBACK.md` |
| D04, D07, O08, Section 9.1 | US-020, US-021, US-022; issues #20, #21, #22 | Explicit rider-confirmed KarooMCP staging for one generated draft: device-independent `src/trainair_karoo_export.py` adapter using the official Python MCP Streamable HTTP client; only `hammerhead_auth_status`, `hammerhead_authorization_url`, and `hammerhead_create_workout`; exact `synthetic_steady` power-fraction mapping; server-derived text/identity/source hash; preview + confirmed export + dedicated failed-retry endpoints; migrations 005-006 export attempt state with safe outcomes, idempotent replay and preserved retry receipts; review UI states/retry confirmation and last-known wording; see `KAROO_EXPORT.md`; KarooMCP main `01444a1…` verified, no live OAuth/Hammerhead staging executed yet |
| ENG-D05 | Prototype decision | Start and week-8 placeholders with external-validation warning |
| ENG-D11 | Prototype decision | Open numeric register and fail-closed behavior |
| ENG-D03 / ENG-D04 | Prototype decisions | Seven-zone Coggan metadata, correct zone labels/boundaries, separate session intent, and deferred five-zone presentation mapping (`ZONE_PRESENTATION.md`) |
| ENG-D09 / ENG-D10 | Prototype decisions | Synthetic in-memory port/adapter and rider ownership checks |
| D11 | US-032–US-036; #32–#36 | Pending-only adaptation placeholder; no approved-plan mutation |

## Requirement/status notes

- The current deployment milestone is one authenticated owner on home LAN. See `../requirements/Single_Rider_LAN_Supplement.md`. Multi-rider and internet exposure are Later; open pilot goal/duration, desktop, registration, and Strava decisions are not silently resolved.

- US-038 and US-040 (editing UI, roles and permissions) are deferred and are not implemented.
- US-018 feasibility is proposed; this PR returns explicit `open` diagnostics and invents no thresholds.
- The general four-goal contract and non-event 8/12-week option remain unchanged. The onboarding adapter preserves those goals and durations; the engine prototype still blocks unsupported goal/duration combinations with explicit diagnostics instead of rewriting them.
- `src/trainair_onboarding.py` is the only onboarding-to-engine application adapter. It validates against `onboarding-submission.schema.json`, computes effective values without mutating imports, separately maps supported fields, and omits weekly availability/safety screening with open/proposed diagnostics. See `ONBOARDING_INTEGRATION.md`.
- `src/trainair_actionability.py` classifies every mapping diagnostic and blocks actionable use while `AVAILABILITY_UNMAPPED`, `SAFETY_SCREENING_OPEN`, `UNMAPPED_ONBOARDING_FIELDS`, or other required open diagnostics remain unresolved; generated synthetic/test-only output is withheld from the actionable result. Availability decisions are recorded in `AVAILABILITY_DECISIONS.md`: AV-01, AV-05, AV-06, and AV-07 are **confirmed**; AV-02, AV-03, AV-04, AV-08, AV-09, and AV-10 are **confirmed-with-open-detail**, retaining travel/history, notes privacy, and future engine-contract/production-duration details. The PR #54 design was approved and merged at `fcf7cb9`; active application contracts are `planning-request` 0.4.0, `engine-input` 0.3.0-draft, and `scheduling-result` 0.2.0. Application validation and deterministic synthetic-only scheduling mechanics are implemented in `trainair_scheduling.py` with `ready_for_engine` gated/unreachable; structured-experience template selection is implemented in both engine and scheduling boundary and documented in `docs/engine/STRUCTURED_EXPERIENCE.md`; production engine scheduling remains unimplemented.
- `src/trainair_storage.py` is the single-rider local SQLite adapter (outside the pure engine) implementing the extended `SavedPlanStore` port with numbered migrations, foreign keys, transactions and optimistic revision checks; `src/trainair_plans.py` is the application service for saved plans, resume, decisions and retained version history (current version mutable for decisions; earlier versions immutable/read-only). Migration 003 and the service also persist manual session status/RPE feedback per confirmed placement (`session-feedback` 0.1.0), with adjustment carry-forward only when identity and confirmed placement remain unchanged; migration 004 persists append-only draft generations (`plan_generations`) and `src/trainair_generation.py` builds resolved-slot inputs and invokes only `ValidatedEngine`, keeping output draft/test-only and non-actionable; migrations 005-006 persist Karoo export attempts/retries (`karoo_workout_exports`) and `src/trainair_karoo_export.py` is the KarooMCP adapter; see `SAVED_PLANS.md`, `MANUAL_SESSION_FEEDBACK.md`, `DRAFT_GENERATION.md`, and `KAROO_EXPORT.md`. This is local single-rider prototype persistence only; authentication, multi-rider isolation, encryption, retention/deletion and hosted operation remain open.
- PR #68 packaging evidence, historical for that PR: its installed wheel shipped all contract schemas/examples, rule
  schemas/fixtures, engine fixtures and migrations 001-004 inside `trainair_resources`; the sdist
  carries the canonical resource files under `docs/` and `migrations/` and stages the resource
  subsets into `trainair_resources` when building a wheel (`setup.py`, `MANIFEST.in`). Runtime
  contracts/rules/storage loaders use `trainair_resources` (`importlib.resources`) with repository
  fallback only in source checkouts; `pytest.ini` no longer injects `pythonpath=src` and
  `apps/web/local_api.py` no longer modifies `sys.path`. Clean-wheel CI jobs on Python 3.11/3.12
  build the wheel, install it in a clean `$RUNNER_TEMP` venv, and run
  `scripts/clean_wheel_smoke.py` from outside the checkout with `PYTHONPATH` unset; final reviewed
  head CI run 52483605748 and main merge CI run 52484889380 both succeeded. No schema, training-rule,
  UI, loopback/Host/Origin, revision or actionability behavior changed.
- Final PR #70 evidence boundary: GitHub verifies merge commit `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b`, feature head `a7353a98c88b4dbdd54add887a4aa83a6aa502816423c10b4b54648b9611704f`, PR CI run 52532183997 success, and main CI run 52593917525 success. PR #70 body reports 382 Python/contract tests, 53 web tests, successful web build, clean-wheel smoke with migrations 001-006, and final exact-head review. The reported final-head review is not independently verified: no submitted GitHub review or review thread records it, and the only visible PR comment covers earlier head `3553f45…`. These reported results were not rerun for this documentation-only change.
- Karoo export follow-up packaging: the explicit KarooMCP staging PR extends packaged migrations
  through `006_karoo_export_retries.sql`, adds `trainair_karoo_export` to the declared application
  modules, declares the official `mcp`/`httpx` runtime dependencies, and extends the clean-wheel
  smoke to import the adapter, verify migrations 005-006/attempt schema and exercise offline draft
  mapping. The dedicated retry path preserves prior failed attempts/receipts and blocks unknown/
  staged/in-flight retries; issue #21 was reopened, PR #70 is now merged, and the issue remains open until Eyup acceptance.
  Live Karoo OAuth/staging acceptance remains pending and no live Hammerhead mutation was performed
  by this PR.
- The requirements document labels original periodization, intensity, recovery and FTP-testing material as proposed/open or requiring validation. This PR does not convert it into approved numeric rules.
- KarooMCP staging (issues #20/#21/#22) is implemented only behind the explicit draft-export authorization boundary. Issue #21's pre-export validation criteria are covered for the supported exact `synthetic_steady` power-fraction subset (unsupported steps/targets fail closed with actionable codes/messages and no silent target drop); issue #20 awaits live Karoo OAuth/staging/playback acceptance and approved production targets, and issue #22 awaits demonstrated second-adapter compatibility. KarooMCP has no workout list/read API; the UI says "last known export state", not "synchronized". Only a definitively `failed` outcome can use the dedicated explicit retry endpoint with fresh confirmation and preserved prior attempts/receipts; `unknown`, in-flight and staged outcomes never retry and `unknown` directs manual reconciliation. No automatic retry, update, delete, reconciliation, activity import, Strava, completion assessment or plan adaptation is implemented. Issue #21 was reopened; PR #70 is now merged, and the issue remains open until Eyup acceptance.
- The handoff’s research citations were treated as guardrails, not as independently re-reviewed evidence. No research-optimized 8-week claim is made.

## Contract discrepancies requiring review

1. The original `engine-output.schema.json` did not require `status` and allowed
   missing/unknown statuses to bypass result-specific constraints. This PR
   proposes `x-revision: blocked-result-support`: `status` is required and
   limited to the prototype values `blocked` and `generated`; blocked results
   omit plan identity, sessions, and workouts; generated results require plan
   identity. The final status vocabulary remains open and needs review.
2. The original output contract allowed either `input_hash` or `input_reference`
   through `anyOf`. The revised contract requires deterministic `input_hash`
   and keeps `input_reference` as optional metadata. This is an intentional
   compatibility change and needs review/approval.
3. The original input schema allowed FTP watts without source/method/date. This
   PR adds those proposed fields and requires non-empty source/method plus a
   date whenever `ftp_watts` is present. FTP and critical power remain distinct.
   Requiring FTP metrics for an actual plan is a prototype-specific engine rule,
   not a general requirement for every goal.
4. The original session/workout schemas could not represent zone model, session
   intent, target ranges or synthetic/test-only markers. This PR adds them as
   proposed metadata. Canonical zones are the Coggan seven-zone model (zones
   1–7, including Zone 7 neuromuscular power); the proposed five-zone view is
   documented in `docs/engine/ZONE_PRESENTATION.md` as a deferred presentation
   projection, not a canonical schema change.
5. The original output schema had no diagnostics or assessment placeholders. This PR adds proposed diagnostics and external-validation assessment metadata.
6. The original rule-set envelope rejected the handoff’s required `open_points` and synthetic metadata. This PR proposes those fields and requires the open-point register; an empty array is valid for resolved sets while `draft_unresolved` requires at least one entry. Strict numeric/range typing and boundary-policy validation live in `docs/engine/rules/rule-set.schema.json`; they are not part of `docs/contracts/engine-rule-set.schema.json`.
7. The original contract determinism note said no engine was implemented. This PR implements the pure foundation and updates that note; it still does not implement a real rider application.

## Deferred and external validation

- Production numeric rules remain unresolved and blocked. The complete fixture
  is synthetic/test-only; its zone ranges and numeric values are not approved
  training guidance. Only that activatable fixture requires explicit seven-zone
  ranges, while blocked drafts may leave the boundary policy unresolved.
- The five-zone presentation mapping is a deferred view-layer decision; it must
  not overwrite canonical seven-zone records or session intent.
- Rule loading validates `docs/engine/rules/rule-set.schema.json` and requires
  the stored canonical `content_hash`; missing or mismatched hashes are rejected
  instead of silently repaired.
- FTP assessment protocol, screening, clinical/safety wording, FTP history and replacement behavior require qualified review.
- Zone display-range gaps/overlaps and production boundary policy require review.
- Rule-set ownership, sharing, editing permissions, activation approval, rollback and audit remain open.
- Security baseline, authorization, encryption, retention, logging, privacy and deletion are P0 blockers for single-owner LAN real data. Cross-rider sharing and multi-rider ownership decisions are Later.
- KarooMCP staging adapter now exists behind the explicit review/confirmation boundary (`KAROO_EXPORT.md`); live Karoo OAuth, Hammerhead staging/playback acceptance, additional step/target conversions, and any real Strava/FIT activity integration remain external-validation/open items. No live Karoo or other device mutation was performed by this PR.

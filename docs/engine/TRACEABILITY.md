# Engine traceability

Sources reviewed: `docs/requirements/Cycling_Training_App_Requirements_v2.docx`, `docs/user-stories/Cycling_Training_App_User_Stories_v1.md`, US-012–US-018, US-037–US-045, and the listed data contracts.

| Source | Stories or issues | Expected evidence |
|---|---|---|
| D03, D04, Section 6 | US-012, US-015; #12, #15 | Raise-FTP input, 8-week prototype boundary, FTP metadata and open feasibility behavior |
| D05, D06 | US-012, US-037; #12, #37 | Deterministic interface and separate rule files |
| NFR-ENG-01 | US-037, US-039; #37, #39 | Rule validation, semantic version and canonical content hash |
| NFR-MOD-01 | US-045; #45 | Explicit module boundaries and independent tests |
| NFR-STUB-01 | US-044; #44 | Complete stub register |
| ENG-D05 | Prototype decision | Start and week-8 placeholders with external-validation warning |
| ENG-D11 | Prototype decision | Open numeric register and fail-closed behavior |
| ENG-D03 / ENG-D04 | Prototype decisions | Zone labels, explicit boundary policy and separate session intent |
| ENG-D09 / ENG-D10 | Prototype decisions | Synthetic in-memory port/adapter and rider ownership checks |
| D11 | US-032–US-036; #32–#36 | Pending-only adaptation placeholder; no approved-plan mutation |

## Requirement/status notes

- US-038 and US-040 (editing UI, roles and permissions) are deferred and are not implemented.
- US-018 feasibility is proposed; this PR returns explicit `open` diagnostics and invents no thresholds.
- The general four-goal contract and non-event 8/12-week option remain unchanged.
- The requirements document labels original periodization, intensity, recovery and FTP-testing material as proposed/open or requiring validation. This PR does not convert it into approved numeric rules.
- The handoff’s research citations were treated as guardrails, not as independently re-reviewed evidence. No research-optimized 8-week claim is made.

## Contract discrepancies requiring review

1. The original `engine-output.schema.json` did not require `status` and allowed
   missing/unknown statuses to bypass result-specific constraints. This PR
   proposes `x-revision: blocked-result-support`: `status` is required and
   enumerated; blocked results omit plan identity, sessions, and workouts;
   generated results require plan identity.
2. The original input schema allowed FTP watts without source/method/date. This
   PR adds those proposed fields and requires them whenever `ftp_watts` is
   present. FTP and critical power remain distinct.
3. The original session/workout schemas could not represent zone model, session intent, target ranges or synthetic/test-only markers. This PR adds them as proposed metadata; they do not approve training rules.
4. The original output schema had no diagnostics or assessment placeholders. This PR adds proposed diagnostics and external-validation assessment metadata.
5. The original rule-set envelope rejected the handoff’s required `open_points` and synthetic metadata. This PR proposes those fields and requires the open-point register.
6. The original contract determinism note said no engine was implemented. This PR implements the pure foundation and updates that note; it still does not implement a real rider application.

## Deferred and external validation

- Production numeric rules remain unresolved and blocked. The complete fixture
  is synthetic/test-only; its zone ranges and numeric values are not approved
  training guidance. Only that activatable fixture requires explicit six-zone
  ranges, while blocked drafts may leave the boundary policy unresolved.
- Rule loading validates `docs/engine/rules/rule-set.schema.json` and requires
  the stored canonical `content_hash`; missing or mismatched hashes are rejected
  instead of silently repaired.
- FTP assessment protocol, screening, clinical/safety wording, FTP history and replacement behavior require qualified review.
- Zone display-range gaps/overlaps and production boundary policy require review.
- Rule-set ownership, sharing, editing permissions, activation approval, rollback and audit remain open.
- Security baseline, authorization, encryption, retention, logging, privacy and deletion remain open.
- Strava, Karoo and FIT/ZWO capabilities remain external-validation items; no integration is implemented.

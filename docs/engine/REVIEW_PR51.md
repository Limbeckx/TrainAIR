# Independent review of merged PR #51

**Reviewed PR:** [#51 — feat(engine): map confirmed onboarding submissions](https://github.com/Limbeckx/TrainAIR/pull/51)
**Reviewed head:** `f5d0b12a25b0155804064366fceb37f072009204f96b120bbb8a57023f863b7e`
**Merged commit:** `0a65d7bc0b681e83e4e31aa115cafbdd244f40492ac9e02f276577fe0516ee9c`
**Base:** `dfcf60de36200099f56c09ef0faea5270a2af717c23deecdd9d6c2e4d079f27c` (`main` at merge)
**Review scope:** read-only review of the merged tree plus targeted synthetic probes; no files were changed during the review. All identifiers and values are synthetic.

## Reviewed materials

- PR #51 body, commits, and CI history; PR body still contains the historical line “unmerged for review” although the PR is merged (see F-03).
- `src/trainair_onboarding.py`
- `tests/trainair_engine/test_onboarding_adapter.py`
- `docs/engine/ONBOARDING_INTEGRATION.md`
- `docs/contracts/onboarding-submission.schema.json`, `engine-input.schema.json`, `engine-output.schema.json`, `goal.schema.json`
- `docs/engine/rules/rule-set.schema.json`, `raise-ftp-8w.draft.json`, and both synthetic test-only rule fixtures
- Issues #4, #8–#12, #37, #45 and their evidence comments
- Local test runs at the reviewed head: engine 164 passed, contract 59 passed, web 16 passed, web build passed; CI run `52106213782` passed at `f5d0b12`.

## Findings

### F-01 — Confirmed defect (High, application actionability): test-only generated output is exposed without an actionability gate

**Severity:** High for application use; acceptable only inside explicitly named synthetic mechanics tests.

**Evidence (at PR #51 reviewed head `f5d0b12`):**

- `src/trainair_onboarding.py:534-545` (`run_onboarding_engine`) loads any rule file, invokes `ValidatedEngine`, and returns `OnboardingEngineResult(mapping, output)` without inspecting `mapping.mapping_diagnostics`, `output.test_only`, or `output.synthetic`.
- `tests/trainair_engine/test_onboarding_adapter.py:354-389` calls that public function with `raise-ftp-8w.complete.test-only.json` and obtains generated sessions/workouts while `AVAILABILITY_UNMAPPED`, `SAFETY_SCREENING_OPEN`, and `PROFILE_FIELDS_UNMAPPED` remain in `mapping_diagnostics`.
- Probe at the reviewed tree: `run_onboarding_engine(base_submission, complete_fixture)` returned `status=generated`, `sessions=4`, `workouts=4`, `test_only=True`, with mapping codes `AVAILABILITY_UNMAPPED`, `PROFILE_FIELDS_UNMAPPED`, `SAFETY_SCREENING_OPEN`.
- The complete fixture is marked `synthetic: true`, `validation_status: "test_only_complete"`, `activation: "test_only"`, and the engine output carries synthetic/test-only markers; those markers do not prevent a caller from treating the returned output as actionable.

**Affected files/tests:** `src/trainair_onboarding.py`, `tests/trainair_engine/test_onboarding_adapter.py`, `docs/engine/ONBOARDING_INTEGRATION.md`.

**Follow-up in this PR:** `src/trainair_actionability.py` adds the classification/actionability safeguard outside the pure engine and contracted objects; `run_onboarding_engine` now returns a safeguarded `ActionableOnboardingResult` whose generated test-only or otherwise non-actionable output is withheld (`engine_output is None`, `actionable_output is None`). The safeguard fails closed on every engine diagnostic, unresolved/unknown feasibility, external-validation assessments, missing/unknown/unapproved rule-validation and production-activation states (no generated output is currently actionable), and per-field unmapped accounting. The explicit `run_synthetic_mechanics_proof` retains deterministic mechanics proof only for synthetic `test_only_complete` fixtures and refuses production/non-test fixtures. See `ONBOARDING_INTEGRATION.md`.

### F-02 — Confirmed defect (Medium, input boundary): mapping accepts non-finite numbers for directly copied numeric fields

**Severity:** Medium; engine execution fails closed later, but mapping itself returns a non-actionable/NaN `engine-input`.

**Evidence (at PR #51 reviewed head `f5d0b12`):**

- `src/trainair_onboarding.py:263-301` validates finite numbers for converted fields through `_decimal_number` (kilometers conversions), but `src/trainair_onboarding.py:382-409,453-489` copies goal/event fields directly and `src/trainair_onboarding.py:447-489` copies recent-riding/fitness numeric fields directly after `engine-input` schema validation.
- Python `jsonschema` accepts `float('nan')`/`float('inf')` as JSON-schema `number`; probing `map_confirmed_onboarding` with `weekly_hours=nan`, `weight_kilograms=inf`, `ftp_watts=-inf`, and event `event_elevation_meters=nan` returned a mapped `engine_input` instead of `OnboardingMappingError`.
- Running `run_onboarding_engine` on those inputs later raises `InputContractError` from the pure engine's finite-number guard (`engine_input.recent_riding.weekly_hours must be finite`, etc.) instead of a typed mapping diagnostic.

**Affected files/tests:** `src/trainair_onboarding.py`, `tests/trainair_engine/test_onboarding_adapter.py`.

**Follow-up in this PR:** `_require_finite_number` rejects non-finite values for all directly copied numeric fields with `INVALID_MAPPED_NUMBER` before mapping returns; regression tests cover NaN/Infinity in the adapter and actionability test suites.

### F-03 — Confirmed documentation/process issues (Low): stale PR body and three doc inconsistencies

**Severity:** Low; no runtime effect, but review/merge traceability is stale.

**Evidence:**

- PR #51 body still says “This PR is unmerged for review” although the PR merged at `2026-12-27T13:29:56Z` (`mergedAt` read back from GitHub). A comment has been added to PR #51 noting the merged state and stale sentence.
- `docs/engine/ONBOARDING_INTEGRATION.md:112,117` says `Decimal(value) * 1000`; implementation safely uses `Decimal(str(value)) * 1000` (see `src/trainair_onboarding.py` conversion helpers).
- `docs/engine/README.md:36` lists only `src/trainair_contracts.py` and `src/trainair_rules.py` as application adapters; `src/trainair_onboarding.py` and the new actionability module are also application adapters.
- `apps/web/DESIGN.md:63-64` describes applying corrections then deleting `removed_fields`, whereas the adapter deletes removals then applies corrections; the implementation rejects removal/correction conflicts, so results are equivalent for valid inputs, but the wording should match the documented convention.

**Affected files:** PR #51 body (GitHub), `docs/engine/ONBOARDING_INTEGRATION.md`, `docs/engine/README.md`, `apps/web/DESIGN.md`.

**Follow-up in this PR:** documentation wording corrected and the PR #51 comment added. The historical PR #51 body is intentionally not rewritten by this review PR; the comment records the stale sentence.

## Proposed improvements (not confirmed defects)

1. Emit an explicit mapping diagnostic when an explicitly supplied empty
   `event_ambition` is dropped, rather than making omission only a documented
   behavior. The current behavior is documented and aligned with the web
   prototype; no contract decision is required for a diagnostic, but it was not
   implemented in PR #51.
2. Keep `docs/engine/ONBOARDING_INTEGRATION.md` examples synchronized with API
   names as the actionability wrapper and test-only mechanics proof evolve.
3. Consider a dedicated review checklist item in future adapter PRs for
   application-level actionability gates in addition to unit/schema tests.

## Open product/contract decisions (not defects)

- Weekly availability → dated engine entries requires plan start date, timezone,
  hard/soft semantics, blocked dates, minimum session duration, conflict
  priority, long-ride/max-session semantics, indoor/outdoor placement, and note
  privacy. All are **open**; see `AVAILABILITY_DECISIONS.md`. No mapping was
  implemented.
- Safety screening wording/outcomes and `safety_restrictions` remain open
  (US-011); adult confirmation is eligibility only.
- `goal.created_at = confirmed_at` remains a documented working assumption.
- Identifier/canonicalization governance and rule-set activation approval remain
  open existing repository decisions.
- The pure engine prototype still supports only the 8-week `raise_ftp` slice;
  broader goal/duration support is preserved but blocked with explicit engine
  diagnostics.

## Addendum (2026-12-27)

The availability statements in this historical PR #51 review — including the
“Open product/contract decisions” bullet above that says availability decisions
are open — describe the state at the time of that review and are preserved as
historical findings. They were superseded first by PR #53 and
`docs/engine/AVAILABILITY_DECISIONS.md`: at that PR #53 stage AV-01 and AV-06
were **confirmed**, and AV-02, AV-03, AV-04, AV-05, AV-07, AV-08, AV-09, and
AV-10 were **confirmed-with-open-detail**. Follow-up design review approved in
PR #54 confirmed AV-05 and AV-07 and recorded AV-10 approved defaults
(`0.2.0`, superseded by the follow-up active `0.3.0`), at
https://github.com/Limbeckx/TrainAIR/pull/54#issuecomment-8126048656 (merge
commit `fcf7cb9d1eea00b1dfb13567ac6576de5c39ee68cf4db4f255eee7c1758d29f1`);
the follow-up daily-availability/structured-experience change updates
`engine-input` to `0.2.0-draft`, removes the legacy `weekly_hours` field, and
documents exact experience-level engine behavior in `STRUCTURED_EXPERIENCE.md`;
active application contracts and synthetic-only mechanics are documented in
`AVAILABILITY_SCHEDULING_DESIGN.md`. Current status: AV-01, AV-05, AV-06, and
AV-07 **confirmed**; AV-02, AV-03, AV-04, AV-08, AV-09, and AV-10
**confirmed-with-open-detail** for travel/history, notes privacy, and future
engine-contract/production-duration details. Weekly-to-dated production
scheduling remains unimplemented.

## Verified behaviors without findings

- Submission schema validation includes `onboarding-submission.schema.json` in
  the shared validator registry; confirmed status, valid UTC `confirmed_at`,
  `adult_confirmed`, and rider/rule-set ownership are enforced with typed
  diagnostics.
- Effective values are computed on a copy; removals and corrections are applied
  without mutating `imported_values`; removal/correction conflicts and unknown
  removals are rejected; original submission is preserved.
- Deterministic UUIDv5 IDs use the repository's published helper; no random IDs
  or wall-clock calls are used; `goal.created_at` assumption is documented.
- Field mapping is explicit: units/fields match contracts, event/non-event
  variants are mutually exclusive, FTP provenance is all-or-none, and critical
  power is reported unmapped and never substituted.
- Mapping diagnostics remain separate from contracted `engine-input` and
  `engine-output` objects.
- Rule references are built from `trainair_rules.load_rule_set` after schema and
  canonical hash verification; no hard-coded content hash.
- Production draft returns `blocked` with no `plan_id`, `plan_version`,
  `sessions`, or `workouts` and preserves unresolved-rule diagnostics.
- Pure engine imports no onboarding/web/actionability code; dependency directions
  are documented and covered by boundary tests.
- Test-only fixture generation is explicitly marked synthetic/test-only and
  deterministic; after this PR it is reachable only through
  `run_synthetic_mechanics_proof` with a synthetic `test_only_complete` fixture,
  not through the actionable endpoint.

## Issue #37 closure recommendation

**Recommendation: close after Eyup's explicit approval; do not close autonomously.**

| Acceptance criterion | Status | Evidence |
|---|---|---|
| Engine rules are not embedded throughout onboarding or UI code | Met for current implementation | `apps/web/src/OnboardingFlow.jsx` builds the submission only; engine rules live under `docs/engine/rules/` and `src/trainair_engine/`; web tests pass; adapter imports rule loader, not rule constants. |
| The engine has an explicit boundary and interface | Met | Pure core `src/trainair_engine/` + public facade `trainair_contracts.ValidatedEngine`/`trainair_engine.deterministic_id`; adapter `src/trainair_onboarding.py` depends on public boundaries; boundary tests assert no engine import of onboarding/actionability/web. |
| Rule files have a documented format | Met | `docs/engine/rules/rule-set.schema.json`, `docs/engine/README.md`, `RULE_REGISTRY.md`, rule fixtures, canonical hash validation, loader tests. |
| The application loads rules through the engine module | Met | `src/trainair_onboarding.py` loads via `trainair_rules.load_rule_set`; `run_onboarding_engine`/`run_synthetic_mechanics_proof` use the verified loaded file; tests cover changed-hash files and tampered-file rejection. |

Open points listed in the issue (file count/formats/structure, schema/loading
mechanism) are now documented and tested at the prototype boundary; production
rule activation remains an intentionally open broader decision.

## Issue #45 closure recommendation

**Recommendation: close after Eyup's explicit approval; do not close autonomously.**

| Acceptance criterion | Status | Evidence |
|---|---|---|
| Onboarding contains no prescription logic | Met for current implementation | `apps/web/src/OnboardingFlow.jsx` only builds a confirmed submission; adapter maps fields and delegates to `ValidatedEngine`; no progression/clinical/dose rules in adapter; tests/source scans and boundary tests. |
| The engine does not own UI or device integrations | Met | `src/trainair_engine/` has no web/UI/Strava/Karoo imports; boundary test checks no onboarding/actionability imports; rule fixtures are synthetic only. |
| Modules communicate through explicit interfaces | Met | JSON contracts for onboarding/engine input/output/rules, `ValidatedEngine` facade, `load_rule_set`, and adapter dataclasses; mapping diagnostics kept outside contracted objects. |
| Modules have independent tests and boundary contract tests | Met | Engine/adapter tests (`tests/trainair_engine/`, 186 passing after this PR), contract tests (59 passing), web tests (16 passing) and build; explicit boundary tests and synthetic fixture proof. |
| Allowed dependency directions are documented | Met | `docs/engine/ONBOARDING_INTEGRATION.md` dependency diagram, `docs/engine/README.md` architecture section, architecture-doc assertion test; this PR adds actionability module outside engine/contracts. |

Other issues #4, #8–#12 remain open because not every acceptance criterion is
demonstrably complete in the current prototype (for example availability
mapping/scheduling decisions, safety screening, and broader engine support);
no closure was performed.

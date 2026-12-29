# Stub registry

Every executable stub in this repository is registered below. None is production storage, clinical logic, completed adaptation, or a real provider integration.

## 1. InMemorySyntheticStore

- **Purpose:** exercise narrow rule-set and plan storage ports with synthetic, rider-scoped records.
- **Location:** `src/trainair_engine/in_memory.py`; interfaces in `src/trainair_engine/ports.py`.
- **Limitations:** process-local, volatile, no persistence, no authentication/authorization system, no shared-record support, no concurrency or audit guarantees. Rider isolation is a working assumption, not a completed security design.
- **Intended replacement:** a reviewed storage adapter selected through the same ports, with authorization, encryption, retention, audit and privacy controls decided separately.
- **Owner:** TrainAIR engineering maintainer (Eyup to assign a named owner before release).
- **Review cadence:** at every engine/storage design review and before any real-rider deployment.
- **Removal criteria:** replace with the approved persistent storage implementation and remove this adapter and its synthetic-only tests; do not present it as production storage.

## 2. Placeholder assessment behavior

- **Purpose:** represent the retained start and week-8 FTP assessment choices without implementing a test protocol.
- **Location:** `src/trainair_engine/engine.py` (`_assessments`) and the `assessments` arrays in `docs/engine/rules/`.
- **Limitations:** placeholders only; no maximal test, screening, safety wording, FTP estimation, history update or automatic FTP replacement. External qualified review is required.
- **Intended replacement:** a qualified-review protocol and screening design, followed by an explicit assessment contract and application workflow.
- **Owner:** TrainAIR product owner with a qualified sports-medicine reviewer to be assigned.
- **Review cadence:** before clinical wording or real-rider use; at every requirements review until resolved.
- **Removal criteria:** remove placeholders only after an approved assessment protocol and contract replace them; never convert placeholders into automatic FTP updates.

## 3. Pending-only adaptation placeholder

- **Purpose:** demonstrate that missed-session, illness and pain fixtures cannot mutate an approved plan automatically.
- **Location:** `src/trainair_engine/adaptation.py`.
- **Limitations:** returns only a pending marker/proposal shape. It does not implement clinical escalation, safety blocking, rescheduling rules, rider UI, authorization, audit or approved-plan mutation.
- **Intended replacement:** a separate plan-change proposal workflow using the existing proposal contract, with rider confirmation and qualified safety review.
- **Owner:** TrainAIR engineering maintainer with product/safety review to be assigned.
- **Review cadence:** at every adaptation or feedback workflow review and before release to other riders.
- **Removal criteria:** replace with the reviewed proposal workflow and remove the placeholder after tests prove pending proposals have no approved effect before rider confirmation.

## 4. Synthetic planner fixture behavior

- **Purpose:** exercise deterministic planner mechanics without supplying production training rules.
- **Location:** `docs/engine/rules/test-fixtures/` and synthetic fixtures in `tests/trainair_engine/`.
- **Limitations:** all numeric values are synthetic and test-only; they are not training guidance, research conclusions or approved defaults. They cannot activate the production draft.
- **Intended replacement:** reviewed, versioned rule sets with approved values and explicit activation workflow; synthetic fixtures should remain only for tests.
- **Owner:** TrainAIR engineering maintainer.
- **Review cadence:** at every rule-set change and before any production activation proposal.
- **Removal criteria:** remove test-only activation from the core after an approved production rule-set workflow exists; retain synthetic fixtures only as tests.

## 5. SQLiteSingleRiderStore

- **Purpose:** local single-rider persistence for actual onboarding submissions, planning requests,
  scheduling results, rider decisions, saved plans and retained plan versions (current mutable for
  decisions until superseded; earlier versions immutable/read-only), manual session status/RPE
  feedback per confirmed placement (migration 003), and append-only plan generations for
  confirmed-placement resolved-slot draft workouts (migration 004); replaces the
  stateless runtime-fixture behaviour of the prototype.
- **Location:** `src/trainair_storage.py`; interfaces in `src/trainair_engine/ports.py`
  (`SavedPlanStore`); numbered migrations in `migrations/` include `001_initial.sql`,
  `002_indexes.sql`, `003_session_feedback.sql`, and `004_plan_generations.sql`; the generation
  builder is `src/trainair_generation.py` and the application service is `src/trainair_plans.py`.
- **Limitations:** single-rider local mode only; no authentication/authorization, encryption,
  multi-rider isolation, backup automation, retention/deletion policy, audit log or cross-process
  write coordination beyond SQLite locking/optimistic revision checks. Rider-only notes are
  deliberately excluded. Local OS file access is the only access control. Generated drafts are
  stored as append-only prototype records whose engine output is synthetic/test-only and
  non-actionable, not an approved training plan; runtime `ready_for_engine` and production numeric
  rules remain gated, and there is no activity import/matching, automatic completion, training-load,
  progression or automatic/production adaptation behavior. Draft generations become stale after
  scheduling-decision changes, not after status/RPE feedback alone; earlier versions and their
  generations are read-only.
- **Intended replacement:** reviewed rider-scoped production persistence with authentication,
  authorization, encryption, retention/deletion, backup/monitoring and audit controls before real
  rider data or hosted use.
- **Owner:** TrainAIR engineering maintainer (Eyup to assign a named owner before release).
- **Review cadence:** at every storage/API/security design review and before any real-rider or
  multi-rider deployment.
- **Removal criteria:** replace with the approved persistent storage implementation and remove this
  local single-rider adapter after migration/export and security review; keep SQLite/temp-database
  tests for migration and adapter conformance.

The register owner, final review cadence and removal approval remain open under O11/NFR-STUB-01. Assign a named owner before release.

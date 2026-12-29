# TrainAIR deterministic engine foundation

## Scope and status

This is a reviewable **Python engine foundation**, not a production training application. It implements the pure deterministic core, validated/versioned rule loading, explicit zone metadata, planner mechanics, storage ports, an in-memory synthetic adapter, documentation and tests.

The first slice is an **8-week `raise_ftp` prototype only**. The general goal contract still supports `event`, `raise_ftp`, `get_fit`, and `ride_farther`, and non-event goals still support 8 or 12 weeks. This PR does not change those contracts.

**No real-rider prescriptions are generated.** The production draft is deliberately unresolved and blocked. Only explicitly marked synthetic test fixtures can exercise planner mechanics. All examples use synthetic identifiers and synthetic values; test-only numeric values are not approved training guidance.

## Architecture

```text
UI/onboarding submission -> trainair_onboarding adapter -> ValidatedEngine -> engine core -> ports -> in-memory synthetic adapter
```

The core is `src/trainair_engine/`:

- `engine.py`: pure `generate_plan(engine_input, rule_set)` core interface.
- `trainair_contracts.ValidatedEngine`: public application facade that mandates
  input, rule-set, and output JSON Schema validation before returning a result.
- `trainair_rules.load_rule_set`: filesystem application adapter that validates
  against `rule-set.schema.json` and rejects missing or mismatched stored
  `content_hash` values without rewriting them.
- `src/trainair_onboarding.py`: application adapter from confirmed import-first
  onboarding submissions to `engine-input` and `ValidatedEngine`; see
  `ONBOARDING_INTEGRATION.md`.
- `src/trainair_actionability.py`: application-layer diagnostic classification
  and actionability safeguard outside the pure engine and contracted objects;
  see `ONBOARDING_INTEGRATION.md`.
- `src/trainair_scheduling.py`: application scheduling boundary for active
  `planning-request` 0.4.0 / `scheduling-result` 0.2.0 validation, deterministic
  synthetic-only candidate mechanics, structured-experience profile selection,
  daily-availability enforcement, and fail-closed duration/engine gates; see
  `AVAILABILITY_SCHEDULING_DESIGN.md` and `STRUCTURED_EXPERIENCE.md`.
- `canonical.py`: deterministic JSON bytes and SHA-256 content hashes.
- `zones.py`: zone classification using explicit fixture policy; no interpolation.
- `rules.py`: rule-set envelope validation and fail-closed checks.
- `models.py`: input-boundary structural checks and diagnostics.
- `ports.py`: narrow rule-set and plan storage protocols, plus the `SavedPlanStore` port and explicit
  ownership/not-found/conflict errors for saved plans.
- `in_memory.py`: the only executable storage adapter inside the engine package, scoped to one
  synthetic rider; it remains process-local and is not production storage.
- `adaptation.py`: pending-only placeholder proposal behavior; no approved-plan mutation.
- `src/trainair_storage.py`: SQLite single-rider saved-plan adapter outside the pure engine,
  implementing `SavedPlanStore` with numbered migrations, foreign keys, transactions and optimistic
  revision checks; see `SAVED_PLANS.md`.
- `src/trainair_plans.py`: application service for actual onboarding submission persistence, saved
  plans, rider decisions, reload/resume and retained version history (current version mutable for
  decisions until superseded; earlier versions immutable/read-only); migration 003 adds manual
  session status/RPE feedback for confirmed placements (`MANUAL_SESSION_FEEDBACK.md`); migration 004
  adds append-only draft generations; migration 005 adds minimal Karoo workflow export state for
  explicit one-workout staging and migration 006 preserves failed attempts and adds the dedicated
  explicit retry path for definitively failed exports (`KAROO_EXPORT.md`); IDs and timestamps are
  assigned in this
  application layer. See `SAVED_PLANS.md`, `DRAFT_GENERATION.md` and `KAROO_EXPORT.md`.
- `src/trainair_generation.py`: server-side generation adapter building resolved-slot engine inputs
  from confirmed placements and calling only `ValidatedEngine`; produces draft/test-only,
  non-actionable output; see `DRAFT_GENERATION.md`.
- `src/trainair_submission_values.py`: dependency-light shared resolution of confirmed onboarding
  effective values (import/removal/correction semantics) reused by both the onboarding adapter and
  the scheduling boundary so profile consistency checks cannot drift.
- `src/trainair_karoo_export.py`: device-independent application adapter outside the pure engine for
  explicit rider-confirmed staging of one generated draft/test-only workout through KarooMCP's
  official MCP Streamable HTTP client (`hammerhead_auth_status`,
  `hammerhead_authorization_url`, `hammerhead_create_workout` only), plus pure exact step mapping
  and validation; no engine dependency, no FIT/ZWO generation, no direct Hammerhead REST calls.
  Configuration is server-side environment only; see `KAROO_EXPORT.md`.
- `src/trainair_resources/`: read-only resource loader for JSON contracts, rule schemas/fixtures,
  engine fixtures and SQL migrations; installed wheels package these resources under this package,
  while source checkouts use the repository paths as a development fallback.
- `NEXT_MILESTONES.md`: prioritized follow-up planning (single-owner home-LAN foundation, FIT import,
  explicit manual activity matching, completion-rule decisions, local data/release hardening, and Later
  multi-rider/internet gates); no new numeric rules are approved by it.

**No network, database, UI, Strava, Karoo, or authentication dependency** is allowed in the pure core. The core performs no filesystem, wall-clock, or random-UUID calls. Application adapters in `src/trainair_contracts.py`, `src/trainair_rules.py`, `src/trainair_onboarding.py`, and `src/trainair_actionability.py` load contracts/rule files, map onboarding input, apply the actionability safeguard, and inject validators; the KarooMCP adapter lives outside the engine in `src/trainair_karoo_export.py` and is called only by the saved-plan application service; the pure core remains I/O-free and Karoo-independent. See `REVIEW_PR51.md`, `AVAILABILITY_DECISIONS.md`, `AV10_CONTRACT_MIGRATION_PROPOSAL.md`, `AVAILABILITY_SCHEDULING_DESIGN.md`, `STRUCTURED_EXPERIENCE.md` and `DRAFT_GENERATION.md`, and `REAL_USER_PILOT_READINESS.md` for review findings, recorded availability decisions (PR #54 design approved and merged at `fcf7cb9`), active application contracts `planning-request` 0.4.0 / `engine-input` 0.3.0-draft / `scheduling-result` 0.2.0, exact structured-experience session-template behavior, synthetic-only scheduling mechanics, draft generation flow, open future-engine/travel/privacy details, and the real-user pilot readiness/approval gates.

## Planned application and deployment boundaries

The single-owner LAN milestone adds authentication, account recovery, sessions, reverse-proxy,
storage, and deployment adapters outside the pure engine. Local development remains loopback-only;
LAN deployment requires separate HTTPS, Host/Origin, CSRF, secret, backup, monitoring, and rollback
review. Multi-rider tenancy and internet exposure are Later. See
`../requirements/Single_Rider_LAN_Supplement.md` and `SAVED_PLANS.md`. No such production controls
are implemented by this documentation update.

## Deterministic identifiers and hashes

Canonical JSON uses UTF-8, sorted object keys, compact separators, no insignificant whitespace, and no NaN/Infinity. SHA-256 is calculated over that byte sequence. A rule set’s top-level `content_hash` field is excluded when calculating its own hash; nested references remain part of the content.

Identifiers are UUIDv5 derived from canonical input and rule content using a fixed namespace. The shared helper is the public `trainair_engine.deterministic_id(kind, *parts)` function. This is a **working assumption**, not an approved identifier decision. No random UUIDs or current timestamps are used inside the pure core or onboarding adapter.

## Rule files

- `docs/engine/rules/rule-set.schema.json`: JSON Schema 2020-12 for the prototype rule envelope.
- `docs/engine/rules/raise-ftp-8w.draft.json`: production-like draft with unresolved required numeric rules and `activation: blocked`.
- `docs/engine/rules/test-fixtures/`: explicitly synthetic, test-only complete
  (`0.2.0-test`, with `experience_levels` tags on session templates) and
  unresolved fixtures.

A rule set must contain `rule_set_id`, semantic `version`, `format`, `content_hash`, `validation_status`, `rules`, `ownership_type`, and an explicit `open_points` array. The array may be empty for a resolved rule set, while `draft_unresolved` requires at least one entry. Each rule group needs status and source metadata. Numeric rules retain status, source, external-validation metadata and an open-point string; approved values can later be added without removing that metadata.

Absent values are represented by omission, never `null`. Timestamps use ISO 8601 UTC values ending in `Z`; dates use `YYYY-MM-DD`. Units are explicit in field names.

## Engine behavior

1. Use `trainair_contracts.ValidatedEngine` for application calls. It validates
   input and rules before planning and validates every output. The pure core
   retains structural checks for already-loaded mappings but does not read files.
2. Reject invalid or unresolved rule sets. Production unresolved numeric rules produce a blocked result with zero sessions and no plan ID.
3. Check that rider-owned input, rules, sessions and storage records have the same synthetic `rider_id`. This is a boundary check, not a completed authorization system.
4. Accept only `raise_ftp` and the 8-week prototype rule set. Other goals and durations receive diagnostics; the general four-goal/8-or-12-week contract is unchanged.
5. When FTP watts are used, require FTP source, method and date. Do not substitute critical power or predict FTP from one effort.
6. Start and week-8 FTP assessments are placeholders only when present in a rule fixture. They retain `confirmed-with-open-detail+external-validation` metadata and warnings and never overwrite FTP.
7. Keep session intent separate from intensity zone. The five families are recovery, endurance, threshold development (including sweet-spot and threshold variants), VO2 max, and long endurance. Their unresolved doses are not assigned by production rules.
8. Select session templates from the fixture using `recent_riding.structured_experience` and the shared `sessions_for_experience` selector. The canonical levels and exact test-fixture templates are documented in `STRUCTURED_EXPERIENCE.md`: New = endurance + long endurance (3 week-1 sessions), Some = balanced endurance/sweet-spot/VO2 max/long endurance (4), Experienced = adds threshold (5). Missing or unknown values block with diagnostics. Availability, caps, blocked dates, long-ride day, equipment and rider confirmations remain scheduling-boundary constraints.
9. When optional `resolved_slots` are present, generate only those slots using each slot's
   confirmed date, duration, environment, and template identity through `ValidatedEngine`.
   Missing/duplicate/ambiguous template matches return a blocked diagnostic result with no partial
   sessions or workouts. Runtime saved-plan generation requires `resolved_slots`; legacy inputs
   without it keep the existing behavior. Session IDs derive deterministically from `session_key`.
   All runtime draft output remains test-only and non-actionable (`DRAFT_GENERATION.md`).
10. Use the canonical **Coggan seven-zone model**. Zone 1 is active recovery, Zone 2 endurance, Zone 3 tempo, Zone 4 lactate threshold, Zone 5 `VO2 max`, Zone 6 `anaerobic capacity`, and Zone 7 `neuromuscular power`. Zone gaps and overlaps are rejected using the explicit fixture policy. Sweet-spot range work crosses the Zone 3/4 boundary, and session intent is never inferred from a zone number. A proposed five-zone presentation projection is documented in `ZONE_PRESENTATION.md`; it does not change canonical zones.
11. Return canonical output deterministically for identical canonical input and rule content, including across fresh processes.
12. Do not automatically progress after missed sessions, illness or pain. Feedback produces only a pending proposal requiring rider confirmation; it does not mutate an approved plan.
13. Feasibility remains `open` with explicit diagnostics; no thresholds are invented.

## Contract revisions in this PR

The daily-availability and structured-experience follow-up, plus the day-level
onboarding simplification, revises the active contracts: `planning-request`
0.4.0 (removed `time_zone`; required `structured_experience`, positive
`weekday_targets` = available target, `0` = unavailable/no placement),
`scheduling-result` 0.2.0 (removed `time_zone_iana`), and `engine-input`
0.3.0-draft (required `structured_experience`, removed
`weekly_hours`/`recent_break`/`other_training`; optional `resolved_slots`
and `planning_reference` added for draft generation). Migration and exact engine
mappings are in `STRUCTURED_EXPERIENCE.md` and `DRAFT_GENERATION.md`.

The previous output contract allowed missing or unknown statuses and did not
consistently describe blocked results. This PR proposes `x-revision:
blocked-result-support` in `docs/contracts/engine-output.schema.json`: `status`
is required and limited to `blocked` or `generated`; blocked results omit plan
identity, sessions, and workouts; generated results require plan identity. It
also adds proposed diagnostics, assessment, fitness and synthetic metadata.

The input contract gains proposed FTP source/method/date fields when FTP is used; source and method must be non-empty. The output contract requires `input_hash` for deterministic outputs and keeps `input_reference` optional; this is a proposed compatibility change from the earlier `input_hash`/`input_reference` `anyOf`. The rule-set envelope gains proposed `open_points`, `synthetic`, and `description` metadata; `open_points` may be empty for resolved sets and must be non-empty for `draft_unresolved`. Session and workout contracts gain explicit proposed engine metadata and synthetic/test-only markers. Canonical engine zone metadata remains seven-zone Coggan; the five-zone presentation view is documented separately in `ZONE_PRESENTATION.md`. These are **contract proposals for review**, not approval of training, clinical, device, ownership or sharing rules.

## Installation and commands

From the repository root, using Python 3.11 or newer:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest tests/trainair_engine -q
python -m pytest docs/contracts/tests/test_contracts.py -q
```

CI runs `.github/workflows/ci.yml` on pushes to `main` and pull requests: Python 3.11 and 3.12 jobs run both pytest suites, a clean-wheel job builds the wheel and runs `scripts/clean_wheel_smoke.py` from a clean temporary virtual environment outside the repository, and a web job runs the frontend tests and build. The workflow uses `actions/checkout@v7` because this repository uses the SHA-256 Git object format. The exact local commands and observed results for this PR are listed in the pull-request description.

The installed wheel contains the JSON contract schemas/examples, rule schema/fixtures, engine
fixtures and SQL migrations as package resources. Runtime loaders must access them through
`trainair_resources` (or the existing explicit path override parameters), never through
repository-relative paths derived from `__file__`. Tests run against the editable install rather than
`pythonpath = src`; the CI clean-wheel job verifies imports (including `trainair_karoo_export`), all
packaged resources, migrations 001-006 and a saved-plan resolved-slot draft generation from outside
the checkout without `PYTHONPATH`, plus offline Karoo mapping without network/OAuth.

## Limitations and out of scope

- No UI, onboarding prescription logic, production database, AI component, authentication, production
  Strava/Karoo integration, FIT/ZWO export, clinical protocol, editing permissions, automatic plan
  mutation, or real-rider deployment. The local SQLite saved-plan adapter is single-rider prototype
  persistence outside the engine, not production storage; see `SAVED_PLANS.md`. The explicit
  KarooMCP staging adapter is a non-production external integration for test-only generated drafts
  with live OAuth/Hammerhead acceptance still pending; see `KAROO_EXPORT.md`.
- No production numeric training rules are approved or activated.
- The in-memory adapter is process-local and synthetic only.
- Rider isolation, sharing, roles, editing permissions and activation approval remain open.
- Rule canonicalization/hash/version formats and UUIDv5 identifiers are working assumptions.
- The output/input/session/workout contract changes are proposed and require review.
- The production draft and unresolved test fixture remain blocked. Only the
  explicitly synthetic complete fixture can exercise planner mechanics; its
  numeric values and zone ranges are test-only, not approved training guidance.
- Production numeric progression, recovery, interval-dose, duration, long-ride,
  feasibility, clinical, ownership, sharing, activation, and external-validation
  decisions remain open. No real-rider or production plan is approved.
- External research cited in the handoff is not independently re-reviewed here; no research-optimized periodization, progression, recovery, interval-dose or FTP-testing claim is made.

See `RULE_REGISTRY.md`, `STUB_REGISTRY.md`, and `TRACEABILITY.md` for the complete open-point and review registers.

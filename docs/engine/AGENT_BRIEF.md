# Engine implementation brief

This directory records the agent handoff used for the deterministic-engine foundation PR.

## Mission

Implement the pure Python engine foundation for the first 8-week `raise_ftp` prototype: validated/versioned rule loading, explicit zone metadata, deterministic planner mechanics, storage ports, an in-memory synthetic adapter, documentation and tests.

## Non-negotiable constraints

- Do not generate real-rider prescriptions or invent numeric training rules.
- Use synthetic data only; test-only values are not training guidance.
- Preserve confirmed, confirmed-with-open-detail, working-assumption, proposed, open and external-validation statuses.
- The production draft must fail closed with unresolved required numeric rules and zero sessions.
- Do not change the four-goal or general 8/12-week contracts.
- Do not implement UI, onboarding prescription logic, database, AI, Strava/Karoo integration, clinical protocol, editing permissions or automatic plan mutation.
- Report contradictions and proposed contract revisions instead of silently weakening validation.

## Sources

Read the requirements DOCX, user stories US-012–US-018 and US-037–US-045, and the engine-related contracts listed in the original handoff. See `TRACEABILITY.md` for the mapping and discrepancies.

## Review deliverables

The PR contains the engine package, rule schema/draft/fixtures, storage ports and adapter, README, rule/stub registers, traceability, synthetic examples and pytest tests. It must not push to `main`.

## Remaining review

See `RULE_REGISTRY.md` for every unresolved numeric and rule-set decision, `STUB_REGISTRY.md` for every executable stub, and `TRACEABILITY.md` for contract revisions and external-validation requirements.

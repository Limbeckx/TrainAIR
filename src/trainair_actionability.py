"""Application-level actionability safeguard for onboarding/engine results.

This module lives outside the pure engine and does not modify contracted
``engine-input`` or ``engine-output`` objects. It classifies mapping and engine
diagnostics and determines whether a result may be treated as actionable.
Fail-closed by default: every unresolved or unknown diagnostic/status, engine
diagnostic, unresolved feasibility state, externally validating assessment,
missing/unknown rule-validation or production-activation state, or
synthetic/test-only generated output blocks actionability.

No production activation approval exists in the current contracts, so
``APPROVED_RULE_VALIDATION_STATES`` and ``APPROVED_PRODUCTION_ACTIVATION_STATES``
are intentionally empty. Until explicit approval is added through a reviewed
contract/product decision, no generated output is actionable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

BLOCKING = "blocking"
NON_BLOCKING = "non-blocking"
REQUIRES_PRODUCT_DECISION = "requires_product_decision"


@dataclass(frozen=True)
class DiagnosticPolicy:
    classification: str
    blocks_actionable: bool
    rationale: str


FATAL_MAPPING_DIAGNOSTIC_CODES = (
    "ONBOARDING_SCHEMA_INVALID",
    "SUBMISSION_NOT_OBJECT",
    "SUBMISSION_NOT_CONFIRMED",
    "MISSING_CONFIRMED_AT",
    "INVALID_CONFIRMED_AT",
    "ADULT_CONFIRMATION_REQUIRED",
    "RIDER_ID_MISMATCH",
    "IMPORTED_VALUES_REQUIRED",
    "RIDER_CORRECTIONS_REQUIRED",
    "INVALID_REMOVED_FIELDS",
    "REMOVED_CONTROL_FIELD",
    "REMOVED_FIELD_NOT_IMPORTED",
    "REMOVED_FIELD_ALSO_CORRECTED",
    "MISSING_GOAL_TYPE",
    "EVENT_GOAL_HAS_DURATION",
    "NON_EVENT_GOAL_HAS_EVENT_FIELDS",
    "INVALID_MAPPED_NUMBER",
    "NON_INTEGRAL_METER_VALUE",
    "INCOMPLETE_FTP_PROVENANCE",
    "ENGINE_INPUT_SCHEMA_INVALID",
)

MAPPING_DIAGNOSTIC_POLICY: dict[str, DiagnosticPolicy] = {
    code: DiagnosticPolicy(
        BLOCKING,
        True,
        "Fatal mapping diagnostic: mapping stops, so no actionable engine input can be produced.",
    )
    for code in FATAL_MAPPING_DIAGNOSTIC_CODES
}
MAPPING_DIAGNOSTIC_POLICY.update({
    "PROFILE_FIELDS_UNMAPPED": DiagnosticPolicy(
        NON_BLOCKING,
        False,
        "display_name and email are profile fields intentionally excluded from engine-input; "
        "they do not change planning semantics.",
    ),
    "AVAILABILITY_UNMAPPED": DiagnosticPolicy(
        REQUIRES_PRODUCT_DECISION,
        True,
        "Weekly availability scheduling is not mapped to dated engine input yet; recorded product "
        "decisions exist, but weekly-to-dated scheduling is not implemented, so actionable planning "
        "cannot proceed without an approved mapping.",
    ),
    "SAFETY_SCREENING_OPEN": DiagnosticPolicy(
        REQUIRES_PRODUCT_DECISION,
        True,
        "Adult confirmation is eligibility only, not clinical clearance; safety screening wording "
        "and outcomes require qualified review and a product decision.",
    ),
    "UNMAPPED_ONBOARDING_FIELDS": DiagnosticPolicy(
        BLOCKING,
        True,
        "Unknown or unsupported effective onboarding fields cannot be silently ignored for "
        "actionable planning; each must be mapped or explicitly resolved.",
    ),
    "CRITICAL_POWER_NOT_SUBSTITUTED": DiagnosticPolicy(
        BLOCKING,
        True,
        "Critical power is not FTP and was not substituted; actionable planning requires resolved "
        "FTP semantics rather than an alternate metric.",
    ),
})

_UNCLASSIFIED_POLICY = DiagnosticPolicy(
    BLOCKING,
    True,
    "Unclassified mapping diagnostic fails closed for actionable use.",
)

# Every current engine diagnostic is blocking. No engine diagnostic is
# classified non-blocking; adding one requires an explicit policy entry here and
# documented rationale. Unknown codes and unknown/missing statuses also block.
ENGINE_DIAGNOSTIC_POLICY: dict[str, DiagnosticPolicy] = {
    "RULE_SET_REFERENCE_MISMATCH": DiagnosticPolicy(
        BLOCKING, True,
        "Engine input rule-set reference mismatch invalidates plan/rule identity.",
    ),
    "RIDER_OWNERSHIP_MISMATCH": DiagnosticPolicy(
        BLOCKING, True,
        "Rider-owned rule set ownership mismatch blocks actionable use.",
    ),
    "UNSUPPORTED_PROTOTYPE_GOAL": DiagnosticPolicy(
        BLOCKING, True,
        "The engine reported the goal is unsupported by the prototype slice.",
    ),
    "UNSUPPORTED_PLAN_DURATION": DiagnosticPolicy(
        BLOCKING, True,
        "The engine reported the plan duration is unsupported by the prototype slice.",
    ),
    "MISSING_FTP_METADATA": DiagnosticPolicy(
        BLOCKING, True,
        "Required FTP watts/source/method/date metadata is missing or not usable.",
    ),
    "UNRESOLVED_REQUIRED_RULE": DiagnosticPolicy(
        BLOCKING, True,
        "Required production numeric rules remain unresolved; fail closed.",
    ),
    "PRODUCTION_RULES_NOT_APPROVED": DiagnosticPolicy(
        BLOCKING, True,
        "Production rules are not approved; fail closed.",
    ),
    "ZONE_BOUNDARY_ERROR": DiagnosticPolicy(
        BLOCKING, True,
        "Zone boundary validation failed; fail closed.",
    ),
    "FEASIBILITY_OPEN": DiagnosticPolicy(
        BLOCKING, True,
        "Feasibility remains open/unresolved; fail closed.",
    ),
    "ASSESSMENT_EXTERNAL_VALIDATION": DiagnosticPolicy(
        BLOCKING, True,
        "An assessment requires qualified external validation; fail closed.",
    ),
    "SYNTHETIC_TEST_FIXTURE": DiagnosticPolicy(
        BLOCKING, True,
        "Synthetic/test-only mechanics output is quarantined and never actionable.",
    ),
    "MISSING_PLANNING_REFERENCE": DiagnosticPolicy(
        BLOCKING, True,
        "Resolved-slot generation requires saved-plan/version/scheduling reference metadata.",
    ),
    "RESOLVED_SLOTS_EMPTY": DiagnosticPolicy(
        BLOCKING, True,
        "Generation requires at least one resolved confirmed slot; fail closed.",
    ),
    "INVALID_RESOLVED_SLOT": DiagnosticPolicy(
        BLOCKING, True,
        "A resolved slot is malformed or has ambiguous placement identity; fail closed.",
    ),
    "DUPLICATE_RESOLVED_SLOT": DiagnosticPolicy(
        BLOCKING, True,
        "Duplicate confirmed placement/session identity is not accepted; fail closed.",
    ),
    "TEMPLATE_NOT_FOUND": DiagnosticPolicy(
        BLOCKING, True,
        "Resolved slot template identity did not match a selected template; fail closed.",
    ),
    "AMBIGUOUS_TEMPLATE_MATCH": DiagnosticPolicy(
        BLOCKING, True,
        "Resolved slot template identity matched multiple/duplicate templates; fail closed.",
    ),
}
_ENGINE_UNCLASSIFIED_POLICY = DiagnosticPolicy(
    BLOCKING,
    True,
    "Unclassified engine diagnostic code/status fails closed for actionable use.",
)

KNOWN_ENGINE_DIAGNOSTIC_STATUSES = frozenset({
    "open",
    "proposed",
    "working-assumption",
    "external-validation",
    "test-only",
    "confirmed",
    "confirmed-with-open-detail",
    "confirmed-with-open-detail+external-validation",
})

# No feasibility status vocabulary is approved for actionable production use.
# Known unresolved/unknown states and all missing/unknown states fail closed.
APPROVED_FEASIBILITY_STATES: frozenset[str] = frozenset()
UNRESOLVED_FEASIBILITY_STATES = frozenset({
    "open",
    "proposed",
    "working-assumption",
    "unresolved",
    "pending",
})
KNOWN_FEASIBILITY_STATES = UNRESOLVED_FEASIBILITY_STATES | frozenset({
    "feasible",
    "infeasible",
    "blocked",
})

# Intentionally empty until explicit production approval is added through a
# reviewed contract/product decision. Absent synthetic/test_only markers never
# imply approval.
APPROVED_RULE_VALIDATION_STATES: frozenset[str] = frozenset()
KNOWN_RULE_VALIDATION_STATES = frozenset({"draft_unresolved", "test_only_complete"})
APPROVED_PRODUCTION_ACTIVATION_STATES: frozenset[str] = frozenset()
KNOWN_PRODUCTION_ACTIVATION_STATES = frozenset({"blocked", "test_only"})

UNMAPPED_DIAGNOSTIC_FIELD_ALLOWLISTS = {
    "PROFILE_FIELDS_UNMAPPED": frozenset({"display_name", "email"}),
    "AVAILABILITY_UNMAPPED": frozenset({
        "availability_minutes",
        "long_ride_day",
        "max_sessions_per_week",
        "preference",
        "availability_notes",
    }),
}
CRITICAL_POWER_FIELD_PREFIX = "critical_power"


@dataclass(frozen=True)
class ActionabilityAssessment:
    """Decision plus its separate diagnostic classifications and blockers."""

    actionable: bool
    blockers: list[dict[str, Any]]
    diagnostic_classifications: list[dict[str, Any]]


def policy_for_diagnostic(code: str) -> DiagnosticPolicy:
    return MAPPING_DIAGNOSTIC_POLICY.get(code, _UNCLASSIFIED_POLICY)


def classify_mapping_diagnostics(diagnostics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return one deterministic classification row for every mapping diagnostic."""
    rows: list[dict[str, Any]] = []
    for item in diagnostics:
        code = str(item.get("code", ""))
        policy = policy_for_diagnostic(code)
        rows.append({
            **item,
            "classification": policy.classification,
            "blocks_actionable": policy.blocks_actionable,
            "rationale": policy.rationale,
        })
    return sorted(
        rows,
        key=lambda item: (
            str(item.get("code", "")),
            str(item.get("message", "")),
            str(item.get("source", "")),
        ),
    )


def _blocker(
    *,
    code: str,
    message: str,
    status: str,
    source: str,
    classification: str,
    rationale: str,
) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "status": status,
        "source": source,
        "classification": classification,
        "blocks_actionable": True,
        "rationale": rationale,
    }


def _accounted_unmapped_fields(mapping_diagnostics: list[dict[str, Any]]) -> set[str]:
    """Return only fields explicitly listed with allowed diagnostic field metadata."""
    accounted: set[str] = set()
    for item in mapping_diagnostics:
        if not isinstance(item, dict):
            continue
        code = item.get("code")
        fields = item.get("fields")
        if not isinstance(fields, list):
            continue
        declared = {field for field in fields if isinstance(field, str) and field}
        if code in UNMAPPED_DIAGNOSTIC_FIELD_ALLOWLISTS:
            accounted.update(declared & UNMAPPED_DIAGNOSTIC_FIELD_ALLOWLISTS[code])
        elif code == "CRITICAL_POWER_NOT_SUBSTITUTED":
            accounted.update(
                field for field in declared if field.startswith(CRITICAL_POWER_FIELD_PREFIX)
            )
        elif code == "UNMAPPED_ONBOARDING_FIELDS":
            accounted.update(declared)
    return accounted


def _state_blocker(
    *,
    kind: str,
    state: Any,
    known_states: frozenset[str],
    approved_states: frozenset[str],
    prefix: str,
    source: str,
) -> dict[str, Any] | None:
    if not isinstance(state, str) or not state.strip():
        return _blocker(
            code=f"{prefix}_MISSING",
            message=f"{kind} state is missing",
            status="missing",
            source=source,
            classification=BLOCKING,
            rationale=(
                f"Missing {kind.lower()} state fails closed; production approval is never "
                "inferred from synthetic=false, test_only=false, or absent markers."
            ),
        )
    if state not in known_states:
        return _blocker(
            code=f"{prefix}_UNKNOWN",
            message=f"unknown {kind.lower()} state: {state}",
            status=state,
            source=source,
            classification=BLOCKING,
            rationale=f"Unknown {kind.lower()} state fails closed for actionable use.",
        )
    if state not in approved_states:
        return _blocker(
            code=f"{prefix}_NOT_APPROVED",
            message=f"{kind} state is not explicitly approved for production: {state}",
            status=state,
            source=source,
            classification=REQUIRES_PRODUCT_DECISION,
            rationale=(
                f"{kind} is not explicitly approved for production; actionable use remains "
                "blocked until a reviewed production activation approval exists."
            ),
        )
    return None


def assess_actionability(
    mapping_diagnostics: list[dict[str, Any]],
    unmapped_fields: list[str],
    engine_output: dict[str, Any],
    *,
    rule_validation_status: Any = None,
    production_activation_status: Any = None,
) -> ActionabilityAssessment:
    """Assess whether mapped/engine output may be exposed as actionable.

    The assessment is kept outside both contracted engine objects. It fails
    closed on every unresolved/unknown mapping or engine diagnostic, unresolved
    or unknown feasibility, externally validating assessments, missing/unknown
    or unapproved rule-validation/production-activation states, synthetic/test-
    only generated output, and explicitly unaccounted unmapped fields.
    """
    classifications = classify_mapping_diagnostics(mapping_diagnostics)
    blockers: list[dict[str, Any]] = [
        item for item in classifications if item["blocks_actionable"]
    ]

    accounted_fields = _accounted_unmapped_fields(mapping_diagnostics)
    unaccounted_fields = sorted(set(unmapped_fields) - accounted_fields)
    if unaccounted_fields:
        blockers.append(_blocker(
            code="UNCLASSIFIED_UNMAPPED_FIELDS",
            message=(
                "unmapped onboarding fields lack explicit per-field diagnostic accounting: "
                + ", ".join(unaccounted_fields)
            ),
            status="open",
            source="engine-input.schema.json",
            classification=BLOCKING,
            rationale=(
                "Each unmapped field must be explicitly listed by a matching mapping diagnostic; "
                "one diagnostic cannot implicitly account for unrelated unmapped fields."
            ),
        ))

    status = engine_output.get("status")
    if status != "generated":
        blockers.append(_blocker(
            code="ENGINE_OUTPUT_NOT_GENERATED",
            message=f"engine output status is not generated: {status if status else 'missing'}",
            status=str(status or "missing"),
            source="engine-output.schema.json",
            classification=BLOCKING,
            rationale="Only generated output can be considered for actionable use; non-generated results fail closed.",
        ))

    engine_diagnostics = engine_output.get("diagnostics", [])
    if not isinstance(engine_diagnostics, list):
        blockers.append(_blocker(
            code="ENGINE_DIAGNOSTICS_UNKNOWN",
            message="engine diagnostics is not an array",
            status="unknown",
            source="engine-output.schema.json",
            classification=BLOCKING,
            rationale="Malformed or unknown engine diagnostics fail closed.",
        ))
        engine_diagnostics = []
    for item in engine_diagnostics:
        if not isinstance(item, dict):
            blockers.append(_blocker(
                code="ENGINE_DIAGNOSTIC_MALFORMED",
                message="engine diagnostic entry is not an object",
                status="unknown",
                source="engine-output.schema.json",
                classification=BLOCKING,
                rationale="Malformed engine diagnostic entries fail closed.",
            ))
            continue
        code = item.get("code")
        code_text = code if isinstance(code, str) and code else "ENGINE_DIAGNOSTIC_MISSING_CODE"
        raw_status = item.get("status")
        status_text = raw_status if isinstance(raw_status, str) and raw_status else "missing"
        message = str(item.get("message", "engine diagnostic"))
        source = str(item.get("source", "engine-output.schema.json"))
        policy = ENGINE_DIAGNOSTIC_POLICY.get(code_text)
        if policy is None:
            blockers.append(_blocker(
                code=code_text,
                message=message,
                status=status_text,
                source=source,
                classification=BLOCKING,
                rationale="Unknown engine diagnostic code fails closed for actionable use.",
            ))
        elif raw_status is None or status_text not in KNOWN_ENGINE_DIAGNOSTIC_STATUSES:
            blockers.append(_blocker(
                code=code_text,
                message=message,
                status=status_text,
                source=source,
                classification=BLOCKING,
                rationale=(
                    "Missing or unknown engine diagnostic status fails closed for actionable use; "
                    "no diagnostic is implicitly ignored."
                ),
            ))
        elif policy.blocks_actionable:
            blockers.append(_blocker(
                code=code_text,
                message=message,
                status=status_text,
                source=source,
                classification=policy.classification,
                rationale=policy.rationale,
            ))

    if status == "generated" and (
        engine_output.get("test_only") is True
        or engine_output.get("synthetic") is True
        or engine_output.get("rule_set_validation_status") == "test_only_complete"
    ):
        blockers.append(_blocker(
            code="TEST_ONLY_OUTPUT",
            message="synthetic/test-only generated output is quarantined mechanics proof and cannot be actionable",
            status="test-only",
            source="ENGINE-D10",
            classification=BLOCKING,
            rationale="Test-only generated sessions/workouts must never be exposed as production or actionable output.",
        ))

    # Feasibility must be present with an explicitly approved state; currently
    # no feasibility state vocabulary is approved, so every state blocks.
    feasibility = engine_output.get("feasibility")
    if not isinstance(feasibility, dict):
        blockers.append(_blocker(
            code="FEASIBILITY_STATE_MISSING",
            message="engine output feasibility state is missing or malformed",
            status="missing",
            source="engine-output.schema.json",
            classification=BLOCKING,
            rationale="Missing feasibility state fails closed for actionable use.",
        ))
    else:
        feasibility_state = feasibility.get("status")
        if not isinstance(feasibility_state, str) or not feasibility_state.strip():
            blockers.append(_blocker(
                code="FEASIBILITY_STATE_MISSING",
                message="engine output feasibility.status is missing",
                status="missing",
                source="engine-output.schema.json",
                classification=BLOCKING,
                rationale="Missing feasibility status fails closed for actionable use.",
            ))
        elif feasibility_state in APPROVED_FEASIBILITY_STATES:
            pass
        elif feasibility_state in UNRESOLVED_FEASIBILITY_STATES:
            blockers.append(_blocker(
                code="FEASIBILITY_UNRESOLVED",
                message=f"feasibility state is unresolved: {feasibility_state}",
                status=feasibility_state,
                source="engine-output.schema.json",
                classification=REQUIRES_PRODUCT_DECISION,
                rationale="Unresolved feasibility state blocks actionable use.",
            ))
        elif feasibility_state in KNOWN_FEASIBILITY_STATES:
            blockers.append(_blocker(
                code="FEASIBILITY_STATE_NOT_APPROVED",
                message=f"feasibility state is not explicitly approved for production: {feasibility_state}",
                status=feasibility_state,
                source="engine-output.schema.json",
                classification=REQUIRES_PRODUCT_DECISION,
                rationale="No feasibility state is approved for actionable production use; fail closed.",
            ))
        else:
            blockers.append(_blocker(
                code="FEASIBILITY_STATE_UNKNOWN",
                message=f"unknown feasibility state: {feasibility_state}",
                status=feasibility_state,
                source="engine-output.schema.json",
                classification=BLOCKING,
                rationale="Unknown feasibility state fails closed for actionable use.",
            ))

    # Any assessment requiring (or ambiguously stating) external validation blocks.
    assessments = engine_output.get("assessments", [])
    if not isinstance(assessments, list):
        blockers.append(_blocker(
            code="ASSESSMENT_STATE_UNKNOWN",
            message="engine output assessments is not an array",
            status="unknown",
            source="engine-output.schema.json",
            classification=BLOCKING,
            rationale="Malformed or unknown assessments fail closed.",
        ))
        assessments = []
    for item in assessments:
        if not isinstance(item, dict):
            blockers.append(_blocker(
                code="ASSESSMENT_EXTERNAL_VALIDATION_UNKNOWN",
                message="assessment entry is not an object; external validation state is unknown",
                status="unknown",
                source="engine-output.schema.json",
                classification=BLOCKING,
                rationale="Malformed assessment entries fail closed.",
            ))
            continue
        external = item.get("external_validation")
        assessment_status = str(item.get("status", "")).lower().replace("_", "-").replace(" ", "-")
        source = str(item.get("source", "engine-output.schema.json"))
        if external is True or "external-validation" in assessment_status:
            blockers.append(_blocker(
                code="ASSESSMENT_REQUIRES_EXTERNAL_VALIDATION",
                message=str(item.get("warning", "assessment requires external validation")),
                status="external-validation",
                source=source,
                classification=REQUIRES_PRODUCT_DECISION,
                rationale="Any assessment requiring qualified external validation blocks actionable use.",
            ))
        elif external is not False:
            blockers.append(_blocker(
                code="ASSESSMENT_EXTERNAL_VALIDATION_UNKNOWN",
                message="assessment external_validation marker is missing or unknown",
                status="unknown",
                source=source,
                classification=BLOCKING,
                rationale="Missing or unknown external-validation marker fails closed.",
            ))

    rule_validation_state = rule_validation_status
    if rule_validation_state is None:
        rule_validation_state = engine_output.get("rule_set_validation_status")
    state_blocker = _state_blocker(
        kind="rule-validation",
        state=rule_validation_state,
        known_states=KNOWN_RULE_VALIDATION_STATES,
        approved_states=APPROVED_RULE_VALIDATION_STATES,
        prefix="RULE_VALIDATION_STATE",
        source="engine-output.schema.json",
    )
    if state_blocker:
        blockers.append(state_blocker)

    activation_state = production_activation_status
    if activation_state is None:
        activation_state = engine_output.get(
            "production_activation_status",
            engine_output.get("rule_set_activation_status"),
        )
    state_blocker = _state_blocker(
        kind="production-activation",
        state=activation_state,
        known_states=KNOWN_PRODUCTION_ACTIVATION_STATES,
        approved_states=APPROVED_PRODUCTION_ACTIVATION_STATES,
        prefix="PRODUCTION_ACTIVATION_STATE",
        source="rule-set envelope/application approval boundary",
    )
    if state_blocker:
        blockers.append(state_blocker)

    ordered_blockers = sorted(
        blockers,
        key=lambda item: (
            str(item.get("code", "")),
            str(item.get("message", "")),
            str(item.get("source", "")),
        ),
    )
    return ActionabilityAssessment(
        actionable=not ordered_blockers,
        blockers=ordered_blockers,
        diagnostic_classifications=classifications,
    )

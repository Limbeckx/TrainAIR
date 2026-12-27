"""Application-level actionability safeguard for onboarding/engine results.

This module lives outside the pure engine and does not modify contracted
``engine-input`` or ``engine-output`` objects. It classifies mapping diagnostics
and determines whether a result may be treated as actionable. Fail-closed by
default: unknown diagnostics, unresolved required diagnostics, engine blocked
results, and synthetic/test-only generated output all prevent actionability.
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
        "Dated availability, plan-start-date, and timezone semantics are open product decisions; "
        "actionable planning cannot proceed without an approved mapping.",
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


def assess_actionability(
    mapping_diagnostics: list[dict[str, Any]],
    unmapped_fields: list[str],
    engine_output: dict[str, Any],
) -> ActionabilityAssessment:
    """Assess whether mapped/engine output may be exposed as actionable.

    The assessment is kept outside both contracted engine objects. Any
    unclassified diagnostic, required open/product-decision diagnostic, engine
    blocked result, or synthetic/test-only generated output fails closed.
    """
    classifications = classify_mapping_diagnostics(mapping_diagnostics)
    blockers: list[dict[str, Any]] = [
        item for item in classifications if item["blocks_actionable"]
    ]

    # Defensive fail-closed guard: unmapped fields without any explanatory
    # mapping diagnostic cannot be treated as safe to ignore.
    accounted_unmapped_codes = {
        "PROFILE_FIELDS_UNMAPPED",
        "AVAILABILITY_UNMAPPED",
        "CRITICAL_POWER_NOT_SUBSTITUTED",
        "UNMAPPED_ONBOARDING_FIELDS",
    }
    has_unmapped_diagnostic = any(
        item.get("code") in accounted_unmapped_codes for item in mapping_diagnostics
    )
    if unmapped_fields and not has_unmapped_diagnostic:
        blockers.append(_blocker(
            code="UNCLASSIFIED_UNMAPPED_FIELDS",
            message="unmapped onboarding fields have no mapping diagnostic: " + ", ".join(sorted(unmapped_fields)),
            status="open",
            source="engine-input.schema.json",
            classification=BLOCKING,
            rationale="Unmapped fields without a classification fail closed for actionable use.",
        ))

    status = engine_output.get("status")
    engine_diagnostics = engine_output.get("diagnostics", [])
    if status != "generated":
        for item in engine_diagnostics:
            blockers.append(_blocker(
                code=str(item.get("code", "ENGINE_DIAGNOSTIC")),
                message=str(item.get("message", "Engine returned a non-generated result.")),
                status=str(item.get("status", "open")),
                source=str(item.get("source", "engine-output.schema.json")),
                classification=BLOCKING,
                rationale="Engine result is not generated; no actionable plan can be exposed.",
            ))
        if not engine_diagnostics:
            blockers.append(_blocker(
                code="ENGINE_OUTPUT_NOT_GENERATED",
                message="engine output status is not generated",
                status=str(status or "open"),
                source="engine-output.schema.json",
                classification=BLOCKING,
                rationale="Only a generated non-test result could be actionable; missing diagnostics fail closed.",
            ))
    else:
        if (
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
        for item in engine_diagnostics:
            if item.get("status") in {"open", "proposed"}:
                blockers.append(_blocker(
                    code=str(item.get("code", "ENGINE_OPEN_DIAGNOSTIC")),
                    message=str(item.get("message", "Engine reported an unresolved open diagnostic.")),
                    status=str(item.get("status", "open")),
                    source=str(item.get("source", "engine-output.schema.json")),
                    classification=REQUIRES_PRODUCT_DECISION,
                    rationale="Engine reported an unresolved open/proposed diagnostic; actionable use must wait for a decision.",
                ))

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

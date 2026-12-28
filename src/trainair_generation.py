"""Server-side draft generation adapter for saved-plan confirmations.

Builds a resolved-slot engine-input 0.3.0-draft from the saved version's
confirmed placements, invokes only the validated engine facade, and returns a
draft/test-only result plus a separate fail-closed actionability assessment.
This module lives outside the pure engine and does not create rules or change
training prescriptions.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from trainair_actionability import ActionabilityAssessment, assess_actionability
from trainair_contracts import ValidatedEngine
from trainair_onboarding import effective_onboarding_values, map_confirmed_onboarding_with_rule_set
from trainair_scheduling import planned_session_templates
from trainair_engine.canonical import canonical_hash


class GenerationError(ValueError):
    """Typed generation boundary error converted to an API validation error."""

    def __init__(self, message: str, *, code: str, status_code: int = 422):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.diagnostics = [{"code": code, "message": message}]


@dataclass(frozen=True)
class GenerationOutcome:
    engine_input: dict[str, Any]
    engine_output: dict[str, Any]
    input_hash: str
    scheduling_input_hash: str
    actionability: ActionabilityAssessment


def _placement_details(result: dict[str, Any], placement: dict[str, Any]) -> dict[str, Any]:
    session_key = placement.get("session_key")
    alternative_id = placement.get("alternative_id")
    slot_id = placement.get("slot_id")
    if not isinstance(session_key, str) or not session_key:
        raise GenerationError("confirmed placement is missing session_key", code="INVALID_CONFIRMED_PLACEMENT")
    if (alternative_id is None) == (slot_id is None):
        raise GenerationError("confirmed placement must have exactly one placement reference", code="INVALID_CONFIRMED_PLACEMENT")
    if alternative_id is not None:
        candidates = [
            item for item in (result.get("placement_alternatives") or [])
            if item.get("session_key") == session_key and item.get("alternative_id") == alternative_id
        ]
    else:
        candidates = [
            item for item in (result.get("planned_slots") or [])
            if item.get("session_key") == session_key and item.get("slot_id") == slot_id
        ]
    if len(candidates) != 1:
        raise GenerationError(
            "confirmed placement does not resolve to one scheduling placement",
            code="INVALID_CONFIRMED_PLACEMENT",
        )
    return candidates[0]


def _template_for_session(
    planning_request: dict[str, Any],
    rule_set: dict[str, Any],
    session_key: str,
    identity_seed: str,
) -> dict[str, Any] | None:
    prototype = rule_set["rules"]["prototype"]
    duration_minutes = prototype["required_numeric_rules"]["session_duration_minutes"]["value"]
    templates = planned_session_templates(
        planning_request,
        rule_set,
        duration_minutes=duration_minutes,
        identity_seed=identity_seed,
    )
    matches = [template for template in templates if template["session_key"] == session_key]
    return matches[0] if len(matches) == 1 else None


def build_resolved_slots(
    *,
    planning_request: dict[str, Any],
    result: dict[str, Any],
    confirmed_placements: list[dict[str, Any]],
    rule_set: dict[str, Any],
    identity_seed: str,
) -> list[dict[str, Any]]:
    seen_sessions: set[str] = set()
    seen_placements: set[str] = set()
    slots: list[dict[str, Any]] = []
    for placement in sorted(confirmed_placements, key=lambda item: str(item.get("session_key", ""))):
        session_key = placement.get("session_key")
        if not isinstance(session_key, str) or not session_key:
            raise GenerationError("confirmed placement is missing session_key", code="INVALID_CONFIRMED_PLACEMENT")
        if session_key in seen_sessions:
            raise GenerationError(f"duplicate confirmed session placement: {session_key}", code="DUPLICATE_CONFIRMED_PLACEMENT")
        seen_sessions.add(session_key)
        if (placement.get("alternative_id") is None) == (placement.get("slot_id") is None):
            raise GenerationError("confirmed placement must have exactly one placement reference", code="INVALID_CONFIRMED_PLACEMENT")
        placement_key = (
            f"alternative:{placement['alternative_id']}" if placement.get("alternative_id") is not None
            else f"slot:{placement['slot_id']}"
        )
        if placement_key in seen_placements:
            raise GenerationError(f"duplicate confirmed placement reference: {placement_key}", code="DUPLICATE_CONFIRMED_PLACEMENT")
        seen_placements.add(placement_key)
        detail = _placement_details(result, placement)
        template = _template_for_session(planning_request, rule_set, session_key, identity_seed)
        if template is None:
            # Preserve the slot for ValidatedEngine to fail closed with a blocked
            # diagnostic result (no partial sessions/workouts).
            template = {
                "week": detail.get("week", 1),
                "family": "__unmatched_template__",
                "variant": "",
                "template_index": 999999,
            }
        slot: dict[str, Any] = {
            "session_key": session_key,
            "week": template["week"],
            "family": template["family"],
            "template_index": template["template_index"],
            "scheduled_date": detail["scheduled_date"],
            "duration_minutes": detail["duration_minutes"],
            "duration_source": deepcopy(detail["duration_source"]),
            "environment": detail["environment"],
        }
        if template.get("variant"):
            slot["variant"] = template["variant"]
        if placement.get("alternative_id") is not None:
            slot["alternative_id"] = placement["alternative_id"]
        else:
            slot["slot_id"] = placement["slot_id"]
        slots.append(slot)
    return slots


def generate_draft_from_saved_plan(
    *,
    submission: dict[str, Any],
    plan_id: str,
    version: dict[str, Any],
    result: dict[str, Any],
    confirmed_placements: list[dict[str, Any]],
    rule_set: dict[str, Any],
    identity_seed: str,
    validators: dict[str, Any],
) -> GenerationOutcome:
    mapping = map_confirmed_onboarding_with_rule_set(submission, rule_set, validators=validators)
    effective = effective_onboarding_values(submission)
    expected_experience = version["planning_request"].get("structured_experience")
    if effective.get("structured_experience") != expected_experience:
        raise GenerationError(
            "Planning request structured_experience does not match the saved onboarding submission."
            " Confirm a consistent onboarding submission and planning request before generating.",
            code="PLANNING_REQUEST_SUBMISSION_MISMATCH",
        )
    if not confirmed_placements:
        raise GenerationError(
            "At least one confirmed calendar placement is required to generate a draft.",
            code="RESOLVED_SLOTS_REQUIRED",
        )
    resolved_slots = build_resolved_slots(
        planning_request=version["planning_request"],
        result=result,
        confirmed_placements=confirmed_placements,
        rule_set=rule_set,
        identity_seed=identity_seed,
    )
    if not resolved_slots:
        raise GenerationError(
            "At least one resolved slot is required to generate a draft.",
            code="RESOLVED_SLOTS_REQUIRED",
        )
    engine_input = deepcopy(mapping.engine_input)
    engine_input["planning_reference"] = {
        "plan_id": plan_id,
        "plan_version_id": version["version_id"],
        "plan_version_number": version["version_number"],
        "scheduling_result_id": result["result_id"],
        "scheduling_input_hash": result["input_hash"],
    }
    engine_input["resolved_slots"] = resolved_slots
    engine_output = generate_resolved_engine_input(
        engine_input=engine_input,
        rule_set=rule_set,
        validators=validators,
    )
    prototype = rule_set.get("rules", {}).get("prototype", {})
    actionability = assess_actionability(
        mapping.mapping_diagnostics,
        mapping.unmapped_fields,
        engine_output,
        rule_validation_status=engine_output.get("rule_set_validation_status"),
        production_activation_status=prototype.get("activation") if isinstance(prototype, dict) else None,
    )
    if engine_output.get("status") == "generated":
        if engine_output.get("synthetic") is not True or engine_output.get("test_only") is not True:
            raise GenerationError(
                "Runtime generation must remain draft/test-only; refusing non-draft output.",
                code="GENERATION_NOT_DRAFT",
            )
        if actionability.actionable:
            raise GenerationError(
                "Runtime generation must remain non-actionable draft output; refusing actionable result.",
                code="GENERATION_NOT_DRAFT",
            )
    return GenerationOutcome(
        engine_input=engine_input,
        engine_output=engine_output,
        input_hash=engine_output.get("input_hash") or canonical_hash(engine_input),
        scheduling_input_hash=result["input_hash"],
        actionability=actionability,
    )


def generate_resolved_engine_input(
    *,
    engine_input: dict[str, Any],
    rule_set: dict[str, Any],
    validators: dict[str, Any],
) -> dict[str, Any]:
    """Runtime generation boundary: resolved_slots are mandatory.

    Legacy engine tests may still call ValidatedEngine with legacy 0.2/0.3
    inputs without resolved_slots; saved-plan runtime generation must pass
    through this explicit guard first.
    """
    if not isinstance(engine_input, dict) or not engine_input.get("resolved_slots"):
        raise GenerationError(
            "Runtime saved-plan generation requires resolved_slots.",
            code="RESOLVED_SLOTS_REQUIRED",
        )
    input_errors = list(validators["engine-input"].iter_errors(engine_input))
    if input_errors:
        raise GenerationError(
            "resolved-slot engine input failed engine-input 0.3.0-draft validation: "
            + "; ".join(error.message for error in input_errors),
            code="GENERATION_INPUT_INVALID",
        )
    return ValidatedEngine(validators=validators).generate_plan(engine_input, rule_set)

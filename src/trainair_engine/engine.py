"""Pure deterministic planner interface.

The core accepts already-loaded mappings. Validator callables may be supplied by
an application adapter, but the public application boundary is expected to use
``trainair_contracts.ValidatedEngine`` so JSON Schema validation is mandatory.
The core itself never reads files or uses network, database, wall-clock, or
random-ID services.
"""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
from typing import Any, Callable

from .canonical import canonical_hash, deterministic_id
from .models import InputContractError, diagnostic, validate_engine_input_shape
from .rules import (
    STRUCTURED_EXPERIENCE_LEVELS,
    RuleSetError,
    sessions_for_experience,
    validate_rule_set,
)
from .zones import ZoneBoundaryError, classify_power_fraction

_FTP_FIELDS = ("ftp_watts", "ftp_source", "ftp_method", "ftp_date")


def _id(kind: str, *parts: Any) -> str:
    return deterministic_id(kind, *parts)


def _run_validator(validator: Callable[[dict[str, Any]], Any] | None, value: dict[str, Any], label: str) -> None:
    if validator is None:
        return
    result = validator(value)
    errors = getattr(result, "iter_errors", None)
    if callable(errors):
        messages = [error.message for error in errors(value)]
        if messages:
            raise InputContractError(f"{label} failed contract validation: {messages}")
    elif result is False:
        raise InputContractError(f"{label} failed contract validation")


def _reference(rule_set: dict[str, Any]) -> dict[str, str]:
    return {
        "rule_set_id": rule_set["rule_set_id"],
        "version": rule_set["version"],
        "content_hash": rule_set["content_hash"],
    }


def _zone_model(rule_set: dict[str, Any]) -> dict[str, str]:
    prototype = rule_set["rules"]["prototype"]
    return {"name": prototype["zone_model"], "version": prototype["zone_model_version"]}


def _midpoint(low: float, high: float) -> float:
    """Return an exact two-decimal midpoint without binary-float gap drift."""
    return float((Decimal(str(low)) + Decimal(str(high))) / Decimal("2"))


def _fitness_metrics(engine_input: dict[str, Any]) -> dict[str, Any]:
    metrics = engine_input.get("fitness_metrics", {})
    return {field: metrics[field] for field in _FTP_FIELDS if field in metrics}


def _structured_experience(engine_input: dict[str, Any]) -> Any:
    recent = engine_input.get("recent_riding")
    if not isinstance(recent, dict):
        return None
    return recent.get("structured_experience")


def _assessments(rule_set: dict[str, Any]) -> list[dict[str, Any]]:
    assessments = []
    for item in rule_set["rules"]["prototype"].get("assessments", []):
        assessments.append({
            "timing": item["timing"],
            "status": item["status"],
            "warning": "Placeholder only; protocol, screening, safety wording, and FTP history require qualified external validation.",
            "source": item.get("source", "ENG-D05"),
            "external_validation": True,
        })
    return sorted(assessments, key=lambda item: (item["timing"] != "start", item["timing"]))


def _base_result(engine_input: dict[str, Any], rule_set: dict[str, Any], diagnostics: list[dict[str, str]], *, blocked: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {
        "rider_id": engine_input["rider_id"],
        "engine_output_id": _id("output", engine_input, rule_set),
        "input_hash": canonical_hash(engine_input),
        "rule_set_reference": _reference(rule_set),
        "diagnostics": sorted(diagnostics, key=lambda item: (item["code"], item["message"])),
        "warnings": [item["message"] for item in diagnostics],
        "feasibility": {
            "status": "open",
            "warnings": ["Feasibility thresholds are not defined; no feasibility conclusion is made."],
        },
        "status": "blocked" if blocked else "generated",
        "zone_model": _zone_model(rule_set),
    }
    if not blocked:
        result["sessions"] = []
    if rule_set.get("synthetic") is True:
        result["synthetic"] = True
        result["test_only"] = True
    if rule_set.get("validation_status"):
        result["rule_set_validation_status"] = rule_set["validation_status"]
    metrics = _fitness_metrics(engine_input)
    if metrics:
        result["fitness_metrics"] = metrics
    assessments = _assessments(rule_set)
    if assessments:
        result["assessments"] = assessments
    return result


def _blocked(engine_input: dict[str, Any], rule_set: dict[str, Any], diagnostics: list[dict[str, str]]) -> dict[str, Any]:
    # Blocked results deliberately omit plan_id, plan_version, sessions and workouts.
    return _base_result(engine_input, rule_set, diagnostics, blocked=True)


def _generated(engine_input: dict[str, Any], rule_set: dict[str, Any]) -> dict[str, Any]:
    prototype = rule_set["rules"]["prototype"]
    plan_id = _id("plan", engine_input, rule_set["content_hash"])
    sessions = []
    workouts = []
    experience = engine_input["recent_riding"]["structured_experience"]
    specs = sorted(
        sessions_for_experience(prototype["synthetic_plan"], experience),
        key=lambda item: (item["week"], item["date"], item["family"], item.get("variant", "")),
    )
    for index, spec in enumerate(specs):
        target = spec["target_power_range"]
        midpoint = _midpoint(target["low"], target["high"])
        zone = classify_power_fraction(midpoint, prototype["boundary_policy"])
        session_id = _id("session", plan_id, index)
        workout_id = _id("workout", session_id)
        intent = spec.get("variant", spec["family"])
        session: dict[str, Any] = {
            "rider_id": engine_input["rider_id"],
            "session_id": session_id,
            "plan_id": plan_id,
            "plan_version": rule_set["version"],
            "scheduled_date": spec["date"],
            "purpose": intent,
            "duration_minutes": spec["duration_minutes"],
            "intensity": {"power_ftp_fraction": midpoint},
            "workout_id": workout_id,
            "status": "scheduled",
            "version": 1,
            "session_intent": intent,
            "zone_model": _zone_model(rule_set),
            "zone": zone["zone"],
            "zone_label": zone["label"],
            "target_power_range": target,
            "synthetic": True,
            "test_only": True,
        }
        workout: dict[str, Any] = {
            "rider_id": engine_input["rider_id"],
            "workout_id": workout_id,
            "canonical_version": "0.1.0-test",
            "name": f"Synthetic {intent}",
            "steps": [{
                "order": 1,
                "step_type": "synthetic_steady",
                "duration_seconds": spec["duration_minutes"] * 60,
                "target": {"power_ftp_fraction": midpoint},
            }],
            "synthetic": True,
            "test_only": True,
        }
        sessions.append(session)
        workouts.append(workout)
    diagnostics = [
        diagnostic("FEASIBILITY_OPEN", "Feasibility thresholds are not defined; no feasibility conclusion is made."),
        diagnostic("ASSESSMENT_EXTERNAL_VALIDATION", "FTP assessment placeholders require qualified external validation.", status="external-validation", source="ENG-D05"),
        diagnostic("SYNTHETIC_TEST_FIXTURE", "Sessions are synthetic test mechanics, not approved training guidance.", status="test-only", source="SYNTHETIC-FIXTURE"),
    ]
    result = _base_result(engine_input, rule_set, diagnostics)
    result.update({
        "plan_id": plan_id,
        "plan_version": rule_set["version"],
        "sessions": sessions,
        "workouts": workouts,
        "status": "generated",
    })
    return result


def _resolved_slot_diagnostics(engine_input: dict[str, Any], rule_set: dict[str, Any]) -> list[dict[str, str]]:
    diagnostics: list[dict[str, str]] = []
    slots = engine_input.get("resolved_slots")
    reference = engine_input.get("planning_reference")
    if not isinstance(reference, dict) or not all(
        field in reference for field in (
            "plan_id", "plan_version_id", "plan_version_number",
            "scheduling_result_id", "scheduling_input_hash",
        )
    ):
        diagnostics.append(diagnostic(
            "MISSING_PLANNING_REFERENCE",
            "runtime generation with resolved_slots requires planning_reference metadata",
            source="engine-input.schema.json",
        ))
    if not isinstance(slots, list) or not slots:
        diagnostics.append(diagnostic(
            "RESOLVED_SLOTS_EMPTY",
            "resolved_slots must be a non-empty array for generation",
            source="engine-input.schema.json",
        ))
        return diagnostics
    experience = _structured_experience(engine_input)
    if experience not in STRUCTURED_EXPERIENCE_LEVELS:
        return diagnostics
    templates = sessions_for_experience(rule_set["rules"]["prototype"]["synthetic_plan"], experience)
    seen_sessions: set[str] = set()
    seen_placements: set[str] = set()
    seen_templates: set[int] = set()
    for index, slot in enumerate(slots):
        label = f"resolved_slots[{index}]"
        if not isinstance(slot, dict):
            diagnostics.append(diagnostic("INVALID_RESOLVED_SLOT", f"{label} must be an object", source="engine-input.schema.json"))
            continue
        session_key = slot.get("session_key")
        alternative_id = slot.get("alternative_id")
        slot_id = slot.get("slot_id")
        if not isinstance(session_key, str) or not session_key:
            diagnostics.append(diagnostic("INVALID_RESOLVED_SLOT", f"{label} requires session_key", source="engine-input.schema.json"))
        elif session_key in seen_sessions:
            diagnostics.append(diagnostic(
                "DUPLICATE_RESOLVED_SLOT",
                f"duplicate resolved slot session_key: {session_key}",
                source="engine-input.schema.json",
            ))
        else:
            seen_sessions.add(session_key)
        if (alternative_id is None) == (slot_id is None):
            diagnostics.append(diagnostic(
                "INVALID_RESOLVED_SLOT",
                f"{label} requires exactly one of alternative_id or slot_id",
                source="engine-input.schema.json",
            ))
        else:
            placement_key = f"alt:{alternative_id}" if alternative_id is not None else f"slot:{slot_id}"
            if placement_key in seen_placements:
                diagnostics.append(diagnostic(
                    "DUPLICATE_RESOLVED_SLOT",
                    f"duplicate resolved slot placement reference: {placement_key}",
                    source="engine-input.schema.json",
                ))
            else:
                seen_placements.add(placement_key)
        required = ("week", "family", "template_index", "scheduled_date", "duration_minutes", "duration_source", "environment")
        missing = [field for field in required if field not in slot]
        if missing:
            diagnostics.append(diagnostic(
                "INVALID_RESOLVED_SLOT",
                f"{label} is missing required fields: {', '.join(missing)}",
                source="engine-input.schema.json",
            ))
            continue
        template_index = slot.get("template_index")
        if isinstance(template_index, bool) or not isinstance(template_index, int):
            matching = [
                (idx, spec) for idx, spec in enumerate(templates)
                if spec["week"] == slot.get("week")
                and spec["family"] == slot.get("family")
                and spec.get("variant", "") == slot.get("variant", "")
            ]
            if len(matching) > 1:
                diagnostics.append(diagnostic(
                    "AMBIGUOUS_TEMPLATE_MATCH",
                    f"{label} template identity matches multiple templates",
                    source="engine-input.schema.json",
                ))
            elif not matching:
                diagnostics.append(diagnostic(
                    "TEMPLATE_NOT_FOUND",
                    f"{label} template identity does not match a selected template",
                    source="engine-input.schema.json",
                ))
            else:
                diagnostics.append(diagnostic(
                    "INVALID_RESOLVED_SLOT",
                    f"{label} requires an integer template_index",
                    source="engine-input.schema.json",
                ))
            continue
        if template_index in seen_templates:
            diagnostics.append(diagnostic(
                "AMBIGUOUS_TEMPLATE_MATCH",
                f"{label} duplicates template identity for template_index {template_index}",
                source="engine-input.schema.json",
            ))
            continue
        seen_templates.add(template_index)
        candidates = [
            (idx, spec) for idx, spec in enumerate(templates)
            if idx == template_index
            and spec["week"] == slot.get("week")
            and spec["family"] == slot.get("family")
            and spec.get("variant", "") == slot.get("variant", "")
        ]
        if not candidates:
            diagnostics.append(diagnostic(
                "TEMPLATE_NOT_FOUND",
                f"{label} template identity does not match a selected template",
                source="engine-input.schema.json",
            ))
        elif len(candidates) > 1:
            diagnostics.append(diagnostic(
                "AMBIGUOUS_TEMPLATE_MATCH",
                f"{label} template identity matches multiple templates",
                source="engine-input.schema.json",
            ))
    return diagnostics


def _generated_resolved(engine_input: dict[str, Any], rule_set: dict[str, Any]) -> dict[str, Any]:
    prototype = rule_set["rules"]["prototype"]
    plan_id = _id("plan", engine_input, rule_set["content_hash"])
    experience = engine_input["recent_riding"]["structured_experience"]
    templates = sessions_for_experience(prototype["synthetic_plan"], experience)
    sessions = []
    workouts = []
    for slot in sorted(engine_input["resolved_slots"], key=lambda item: (item["scheduled_date"], item["session_key"])):
        template_index = slot["template_index"]
        spec = templates[template_index]
        target = spec["target_power_range"]
        midpoint = _midpoint(target["low"], target["high"])
        zone = classify_power_fraction(midpoint, prototype["boundary_policy"])
        session_id = _id("session", slot["session_key"])
        workout_id = _id("workout", session_id)
        intent = spec.get("variant", spec["family"])
        template_reference = {
            "week": spec["week"],
            "family": spec["family"],
            "template_index": template_index,
        }
        if spec.get("variant"):
            template_reference["variant"] = spec["variant"]
        session: dict[str, Any] = {
            "rider_id": engine_input["rider_id"],
            "session_id": session_id,
            "plan_id": plan_id,
            "plan_version": rule_set["version"],
            "scheduled_date": slot["scheduled_date"],
            "purpose": intent,
            "duration_minutes": slot["duration_minutes"],
            "intensity": {"power_ftp_fraction": midpoint},
            "workout_id": workout_id,
            "status": "scheduled",
            "version": 1,
            "session_intent": intent,
            "session_family": spec["family"],
            "session_key": slot["session_key"],
            "environment": slot["environment"],
            "zone_model": _zone_model(rule_set),
            "zone": zone["zone"],
            "zone_label": zone["label"],
            "target_power_range": deepcopy(target),
            "template_reference": template_reference,
            "synthetic": True,
            "test_only": True,
        }
        workout: dict[str, Any] = {
            "rider_id": engine_input["rider_id"],
            "workout_id": workout_id,
            "canonical_version": "0.1.0-test",
            "name": f"Synthetic {intent}",
            "steps": [{
                "order": 1,
                "step_type": "synthetic_steady",
                "duration_seconds": slot["duration_minutes"] * 60,
                "target": {"power_ftp_fraction": midpoint},
            }],
            "synthetic": True,
            "test_only": True,
        }
        sessions.append(session)
        workouts.append(workout)
    diagnostics = [
        diagnostic("FEASIBILITY_OPEN", "Feasibility thresholds are not defined; no feasibility conclusion is made."),
        diagnostic("ASSESSMENT_EXTERNAL_VALIDATION", "FTP assessment placeholders require qualified external validation.", status="external-validation", source="ENG-D05"),
        diagnostic("SYNTHETIC_TEST_FIXTURE", "Sessions are synthetic test mechanics, not approved training guidance.", status="test-only", source="SYNTHETIC-FIXTURE"),
    ]
    result = _base_result(engine_input, rule_set, diagnostics)
    result.update({
        "plan_id": plan_id,
        "plan_version": rule_set["version"],
        "sessions": sessions,
        "workouts": workouts,
        "status": "generated",
    })
    return result


def generate_plan(
    engine_input: dict[str, Any],
    rule_set: dict[str, Any],
    *,
    input_validator: Callable[[dict[str, Any]], Any] | None = None,
    rule_set_validator: Callable[[dict[str, Any]], Any] | None = None,
    output_validator: Callable[[dict[str, Any]], Any] | None = None,
) -> dict[str, Any]:
    """Generate a deterministic result or a blocked diagnostic result.

    No approved plan is created for blocked results. Optional validators are
    supplied by the application boundary; the pure core performs structural
    validation even when they are omitted.
    """
    value = deepcopy(engine_input)
    validate_engine_input_shape(value)
    _run_validator(input_validator, value, "engine input")
    rules = validate_rule_set(rule_set, require_complete=False)
    _run_validator(rule_set_validator, rules, "rule set")

    diagnostics: list[dict[str, str]] = []
    reference = value["rule_set_reference"]
    if reference != _reference(rules):
        diagnostics.append(diagnostic("RULE_SET_REFERENCE_MISMATCH", "Engine input rule-set reference does not match the supplied rule set.", source="engine-input.schema.json"))
    if rules["ownership_type"] == "rider" and rules.get("rider_id") != value["rider_id"]:
        diagnostics.append(diagnostic("RIDER_OWNERSHIP_MISMATCH", "Rider-owned rule set belongs to a different synthetic rider.", source="NFR-SEC-01"))
    goal = value["goal"]
    if goal["goal_type"] != "raise_ftp":
        diagnostics.append(diagnostic("UNSUPPORTED_PROTOTYPE_GOAL", "This prototype slice supports only raise_ftp; the general four-goal contract is unchanged.", source="ENG-D02"))
    elif goal.get("duration_weeks") != 8:
        diagnostics.append(diagnostic("UNSUPPORTED_PLAN_DURATION", "This prototype accepts only the 8-week raise_ftp slice; the general 8/12-week contract is unchanged.", source="ENG-D02"))
    experience = _structured_experience(value)
    if experience is None:
        diagnostics.append(diagnostic("MISSING_STRUCTURED_EXPERIENCE", "engine input recent_riding.structured_experience is required to select a documented session template profile.", source="engine-input.schema.json"))
    elif experience not in STRUCTURED_EXPERIENCE_LEVELS:
        diagnostics.append(diagnostic("UNSUPPORTED_STRUCTURED_EXPERIENCE", f"structured_experience {experience!r} is not one of the three documented levels.", source="engine-input.schema.json"))
    metrics = value.get("fitness_metrics", {})
    if "ftp_watts" not in metrics or any(field not in metrics for field in ("ftp_source", "ftp_method", "ftp_date")):
        diagnostics.append(diagnostic("MISSING_FTP_METADATA", "FTP watts, source, method, and date are required; critical power is not substituted.", source="US-015"))
    prototype = rules["rules"]["prototype"]
    unresolved = [
        name for name, rule in prototype["required_numeric_rules"].items()
        if rule.get("status") == "open" or "value" not in rule
    ]
    if unresolved or prototype.get("activation") == "blocked" or rules.get("validation_status") == "draft_unresolved":
        diagnostics.append(diagnostic("UNRESOLVED_REQUIRED_RULE", "Required numeric rules are unresolved; production plan generation is blocked.", source="ENG-D11"))
    if rules.get("validation_status") != "test_only_complete" or rules.get("synthetic") is not True:
        diagnostics.append(diagnostic("PRODUCTION_RULES_NOT_APPROVED", "Only explicitly marked synthetic test fixtures can exercise planner mechanics.", source="ENG-D10"))
    if "resolved_slots" in value:
        diagnostics.extend(_resolved_slot_diagnostics(value, rules))
    if diagnostics:
        result = _blocked(value, rules, diagnostics)
        if output_validator is not None:
            _run_validator(output_validator, result, "engine output")
        return result
    try:
        if "resolved_slots" in value:
            result = _generated_resolved(value, rules)
        else:
            result = _generated(value, rules)
    except ZoneBoundaryError as error:
        result = _blocked(value, rules, [diagnostic("ZONE_BOUNDARY_ERROR", str(error), source="ENG-D03")])
    if output_validator is not None:
        _run_validator(output_validator, result, "engine output")
    return result

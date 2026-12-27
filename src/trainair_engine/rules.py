"""Rule-set envelope and fail-closed validation; no file or network access."""

from __future__ import annotations

from datetime import date as _date
import math
import re
from copy import deepcopy
from typing import Any

from .canonical import canonical_hash


class RuleSetError(ValueError):
    def __init__(self, message: str, code: str = "INVALID_RULE_SET"):
        super().__init__(message)
        self.code = code


_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
_HASH = re.compile(r"^sha256:[0-9a-f]{64}$")
_SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$")
_REQUIRED_RULES = (
    "weekly_progression_percent",
    "recovery_week",
    "interval_dose",
    "session_duration_minutes",
    "long_ride_progression",
)
_FAMILIES = {"recovery", "endurance", "threshold_development", "vo2_max", "long_endurance"}
STRUCTURED_EXPERIENCE_LEVELS = (
    "New to structured training",
    "Some structured rides",
    "Experienced with structured training",
)
_NUMERIC_METADATA = {"status", "source", "external_validation", "open_point"}
_NUMERIC_FIELDS = {
    "value", "week", "volume_reduction_percent", "repeats", "work_seconds",
    "rest_seconds", "weekly_distance_increase_meters",
}
_INTEGER_FIELDS = {
    "week": 1,
    "repeats": 1,
    "work_seconds": 1,
    "rest_seconds": 0,
    "weekly_distance_increase_meters": 0,
}


def _require(condition: bool, message: str, code: str = "INVALID_RULE_SET") -> None:
    if not condition:
        raise RuleSetError(message, code)


def _number(value: Any, label: str) -> None:
    _require(
        not isinstance(value, bool) and isinstance(value, (int, float)),
        f"{label} must be a number, not a string or boolean",
    )
    try:
        numeric = float(value)
    except OverflowError as error:
        raise RuleSetError(f"{label} is outside the supported numeric range") from error
    _require(math.isfinite(numeric), f"{label} must be finite")


def _integer(value: Any, label: str, minimum: int) -> None:
    _require(
        not isinstance(value, bool) and isinstance(value, int) and value >= minimum,
        f"{label} must be an integer greater than or equal to {minimum}",
    )


def _string(value: Any, label: str) -> None:
    _require(isinstance(value, str) and bool(value), f"{label} must be a non-empty string")


def sessions_for_experience(specs: list[dict[str, Any]], experience: str) -> list[dict[str, Any]]:
    """Select fixture session templates for one canonical structured-experience level.

    Specs without an ``experience_levels`` field are legacy/global templates and
    apply to every level. Explicit lists restrict a template to those levels.
    """
    selected: list[dict[str, Any]] = []
    for spec in specs:
        levels = spec.get("experience_levels")
        if levels is None or experience in levels:
            selected.append(spec)
    return selected


def _validate_numeric_rule(name: str, rule: Any, require_complete: bool) -> None:
    _require(isinstance(rule, dict), f"numeric rule must be an object: {name}", "UNRESOLVED_REQUIRED_RULE")
    for field in ("status", "source", "external_validation", "open_point"):
        _require(field in rule, f"numeric rule {name} missing {field}", "UNRESOLVED_REQUIRED_RULE")
    _string(rule["status"], f"numeric rule {name} status")
    _string(rule["source"], f"numeric rule {name} source")
    _string(rule["open_point"], f"numeric rule {name} open_point")
    _require(isinstance(rule["external_validation"], bool), f"numeric rule {name} external_validation must be boolean")
    for field, value in rule.items():
        if field in _NUMERIC_METADATA:
            continue
        _require(field in _NUMERIC_FIELDS, f"numeric rule {name} has unsupported field {field}")
        if field in _INTEGER_FIELDS:
            _integer(value, f"numeric rule {name} field {field}", _INTEGER_FIELDS[field])
        else:
            _number(value, f"numeric rule {name} field {field}")
        if field == "volume_reduction_percent":
            _require(value >= 0, f"numeric rule {name} field {field} must be non-negative")
    if require_complete and (rule.get("status") == "open" or "value" not in rule):
        raise RuleSetError(f"unresolved required numeric rule: {name}", "UNRESOLVED_REQUIRED_RULE")


def _validate_power_range(value: Any, label: str) -> None:
    _require(isinstance(value, dict), f"{label} must be an object")
    _require("low" in value and "high" in value, f"{label} requires low and high boundaries")
    _number(value["low"], f"{label} low")
    _number(value["high"], f"{label} high")
    _require(value["low"] > 0, f"{label} low boundary must be positive")
    _require(value["high"] > 0, f"{label} high boundary must be positive")
    _require(value["low"] <= value["high"], f"{label} high boundary is below its low boundary")


def _validate_boundary_policy(policy: Any, *, require_ranges: bool) -> None:
    _require(isinstance(policy, dict), "boundary_policy must be an object")
    for field in ("id", "status", "source"):
        _string(policy.get(field), f"boundary_policy {field}")
    _require(policy.get("gap_policy") == "reject", "boundary_policy gap_policy must be reject")
    _require(policy.get("overlap_policy") == "reject", "boundary_policy overlap_policy must be reject")
    ranges = policy.get("ranges")
    if "ranges" not in policy:
        _require(not require_ranges, "boundary_policy requires explicit ranges for activatable rules")
        return
    _require(isinstance(ranges, list) and bool(ranges), "boundary_policy ranges must be a non-empty array")
    zones = []
    for index, item in enumerate(ranges):
        label = f"boundary_policy ranges[{index}]"
        _require(isinstance(item, dict), f"{label} must be an object")
        _integer(item.get("zone"), f"{label} zone", 1)
        _require(item["zone"] <= 7, f"{label} zone must be between 1 and 7")
        _string(item.get("label"), f"{label} label")
        _number(item.get("low"), f"{label} low")
        _require(item["low"] >= 0, f"{label} low boundary must be non-negative")
        if "high" in item:
            _number(item["high"], f"{label} high")
            _require(item["high"] > 0, f"{label} high boundary must be positive")
            _require(item["low"] <= item["high"], f"{label} high boundary is below its low boundary")
        zones.append(item["zone"])
    _require(len(zones) == len(set(zones)), "boundary_policy ranges must not contain duplicate zones")
    ordered = sorted(ranges, key=lambda item: item["low"])
    for previous, current in zip(ordered, ordered[1:]):
        if "high" not in previous or current["low"] <= previous["high"]:
            raise RuleSetError("boundary_policy ranges must not overlap", "INVALID_RULE_SET")
    if require_ranges:
        _require(set(zones) == {1, 2, 3, 4, 5, 6, 7}, "activatable boundary_policy must define all seven Coggan zones")


def _validate_assessments(assessments: Any) -> None:
    _require(isinstance(assessments, list), "assessments must be an array when present")
    for index, item in enumerate(assessments):
        label = f"assessments[{index}]"
        _require(isinstance(item, dict), f"{label} must be an object")
        for field in ("timing", "status", "source"):
            _string(item.get(field), f"{label} {field}")
        _require(item["timing"] in {"start", "week_8"}, f"{label} timing must be start or week_8")
        if "placeholder" in item:
            _require(isinstance(item["placeholder"], bool), f"{label} placeholder must be boolean")


def _validate_session_families(families: Any) -> None:
    _require(isinstance(families, list), "session_families is required")
    names = []
    for index, item in enumerate(families):
        label = f"session_families[{index}]"
        _require(isinstance(item, dict), f"{label} must be an object")
        for field in ("family", "status", "source"):
            _string(item.get(field), f"{label} {field}")
        _require(item["family"] in _FAMILIES, f"{label} family is not supported")
        _require(isinstance(item.get("variants"), list), f"{label} variants must be an array")
        _require(all(isinstance(variant, str) and variant for variant in item["variants"]), f"{label} variants must contain strings")
        names.append(item["family"])
    _require(len(names) == len(set(names)), "session_families must not contain duplicates")
    _require(set(names) == _FAMILIES, "prototype requires the five session families")


def _validate_planner(prototype: dict[str, Any], *, require_plan: bool) -> None:
    ranges = prototype.get("target_power_ranges")
    if "target_power_ranges" in prototype:
        _require(isinstance(ranges, dict), "target_power_ranges must be an object")
        for name, value in ranges.items():
            label = f"target_power_ranges.{name}"
            if isinstance(value, dict) and ("low" in value or "high" in value):
                _validate_power_range(value, label)
            elif isinstance(value, dict):
                for variant, power_range in value.items():
                    _validate_power_range(power_range, f"{label}.{variant}")
            else:
                raise RuleSetError(f"{label} must be an object")
    specs = prototype.get("synthetic_plan")
    if "synthetic_plan" not in prototype:
        _require(not require_plan, "synthetic_plan is required for activatable test-only rules")
        return
    _require(isinstance(specs, list), "synthetic_plan must be an array")
    _require(not require_plan or bool(specs), "activatable synthetic_plan must not be empty")
    for index, spec in enumerate(specs):
        label = f"synthetic_plan[{index}]"
        _require(isinstance(spec, dict), f"{label} must be an object")
        for field in ("week", "date", "family", "duration_minutes", "target_power_range"):
            _require(field in spec, f"{label} missing {field}")
        _integer(spec["week"], f"{label} week", 1)
        _string(spec["date"], f"{label} date")
        try:
            _date.fromisoformat(spec["date"])
        except ValueError as error:
            raise RuleSetError(f"{label} date must be a valid ISO date") from error
        _require(spec["family"] in _FAMILIES, f"{label} family is not supported")
        if "variant" in spec:
            _string(spec["variant"], f"{label} variant")
        if "experience_levels" in spec:
            levels = spec["experience_levels"]
            _require(
                isinstance(levels, list) and bool(levels),
                f"{label} experience_levels must be a non-empty array",
            )
            _require(
                all(isinstance(level, str) and level in STRUCTURED_EXPERIENCE_LEVELS for level in levels),
                f"{label} experience_levels contains an unsupported structured experience level",
            )
            _require(
                len(levels) == len(set(levels)),
                f"{label} experience_levels must not contain duplicates",
            )
        _integer(spec["duration_minutes"], f"{label} duration_minutes", 1)
        _validate_power_range(spec["target_power_range"], f"{label} target_power_range")
    if require_plan:
        for experience in STRUCTURED_EXPERIENCE_LEVELS:
            _require(
                bool(sessions_for_experience(specs, experience)),
                f"synthetic_plan has no sessions for structured experience level {experience!r}",
            )


def _validate_rule_set(rule_set: dict[str, Any], *, require_complete: bool) -> dict[str, Any]:
    _require(isinstance(rule_set, dict), "rule set must be an object")
    value = deepcopy(rule_set)
    for field in ("rule_set_id", "version", "format", "content_hash", "validation_status", "rules", "ownership_type", "open_points"):
        _require(field in value, f"missing rule-set field: {field}")
    _require(isinstance(value["rule_set_id"], str) and _ID.fullmatch(value["rule_set_id"]), "invalid rule_set_id")
    _require(isinstance(value["version"], str) and _SEMVER.fullmatch(value["version"]), "version must use semantic version formatting")
    _require(value["format"] == "json", "only JSON rule sets are supported")
    _require(isinstance(value["content_hash"], str) and _HASH.fullmatch(value["content_hash"]), "invalid content_hash")
    _require(value["content_hash"] == canonical_hash(value), "content_hash does not match canonical rule content")
    _require(isinstance(value["validation_status"], str) and bool(value["validation_status"]), "validation_status must be a non-empty string")
    _require(isinstance(value["rules"], dict), "rules must be an object")
    _require(isinstance(value["ownership_type"], str) and value["ownership_type"] in {"rider", "shared"}, "invalid ownership_type")
    if value["ownership_type"] == "rider":
        _require(isinstance(value.get("rider_id"), str) and _ID.fullmatch(value["rider_id"]), "rider-owned rule set requires rider_id")
    else:
        _require("rider_id" not in value, "shared rule set must omit rider_id")
    _require(isinstance(value.get("open_points"), list), "open_points must be an array")
    _require(all(isinstance(item, str) and item for item in value["open_points"]), "open_points must contain non-empty strings")
    if value["validation_status"] == "draft_unresolved":
        _require(bool(value["open_points"]), "draft_unresolved rule set requires at least one open point")
    if "synthetic" in value:
        _require(isinstance(value["synthetic"], bool), "synthetic must be boolean")
    for group_name, group in value["rules"].items():
        _require(isinstance(group, dict), f"rule group must be an object: {group_name}")
        _require("status" in group and "source" in group, f"rule group {group_name} requires status and source")
        _string(group["status"], f"rule group {group_name} status")
        _string(group["source"], f"rule group {group_name} source")
    prototype = value["rules"].get("prototype")
    _require(isinstance(prototype, dict), "rules.prototype is required")
    _require(prototype.get("goal_type") == "raise_ftp", "prototype goal_type must be raise_ftp")
    _require(prototype.get("duration_weeks") == 8 and not isinstance(prototype.get("duration_weeks"), bool), "only the 8-week prototype slice is supported", "UNSUPPORTED_RULE_SET_SLICE")
    _require(isinstance(prototype.get("activation"), str) and prototype["activation"] in {"blocked", "test_only"}, "prototype activation must be blocked or test_only")
    _require(prototype.get("zone_model") == "coggan", "zone_model must be coggan")
    _string(prototype.get("zone_model_version"), "zone_model_version")
    activatable = prototype["activation"] == "test_only"
    _require(
        activatable == (value["validation_status"] == "test_only_complete"),
        "activation and validation_status must agree for a test-only complete rule set",
    )
    _validate_boundary_policy(prototype.get("boundary_policy"), require_ranges=activatable)
    _validate_session_families(prototype.get("session_families"))
    if "assessments" in prototype:
        _validate_assessments(prototype["assessments"])
    numeric = prototype.get("required_numeric_rules")
    _require(isinstance(numeric, dict), "required_numeric_rules is required")
    _require(set(numeric) == set(_REQUIRED_RULES), "required_numeric_rules must contain exactly the five required rules")
    for name in _REQUIRED_RULES:
        _validate_numeric_rule(name, numeric[name], require_complete)
    _validate_planner(prototype, require_plan=activatable)
    if activatable:
        _require(value.get("synthetic") is True and value["validation_status"].startswith("test_only"), "test-only activation requires a synthetic test-only rule set")
    return value


def validate_rule_set(rule_set: dict[str, Any], *, require_complete: bool = False) -> dict[str, Any]:
    """Validate structure and return a copy; malformed input is always a RuleSetError."""
    try:
        return _validate_rule_set(rule_set, require_complete=require_complete)
    except RuleSetError:
        raise
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError) as error:
        raise RuleSetError(f"malformed rule set: {error}") from error

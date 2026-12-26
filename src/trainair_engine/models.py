"""Input-boundary helpers; no I/O, wall clock, or training rules."""

from __future__ import annotations

from typing import Any


class InputContractError(ValueError):
    pass


def require_mapping(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputContractError(f"{path} must be an object")
    return value


def validate_engine_input_shape(value: dict[str, Any]) -> None:
    """Check the non-negotiable input envelope before planning.

    Full Draft 2020-12 validation is performed by an injected contract validator
    at the application boundary. This structural check keeps the pure core
    usable with already-loaded mappings and catches malformed envelopes early.
    """
    require_mapping(value, "engine_input")
    for field in ("rider_id", "engine_input_id", "goal", "rule_set_reference"):
        if field not in value:
            raise InputContractError(f"missing required engine input field: {field}")
    goal = require_mapping(value["goal"], "goal")
    reference = require_mapping(value["rule_set_reference"], "rule_set_reference")
    if "fitness_metrics" in value:
        metrics = require_mapping(value["fitness_metrics"], "fitness_metrics")
        ftp_watts = metrics.get("ftp_watts")
        if ftp_watts is not None and (isinstance(ftp_watts, bool) or not isinstance(ftp_watts, (int, float))):
            raise InputContractError("fitness_metrics.ftp_watts must be a number")
    for field in ("rider_id", "goal_id", "goal_type"):
        if field not in goal:
            raise InputContractError(f"missing required goal field: {field}")
    for field in ("rule_set_id", "version", "content_hash"):
        if field not in reference:
            raise InputContractError(f"missing required rule-set reference field: {field}")
    if goal.get("rider_id") != value["rider_id"]:
        raise InputContractError("goal rider_id does not match engine input rider_id")


def diagnostic(code: str, message: str, *, status: str = "open", source: str = "ENG-D11") -> dict[str, str]:
    return {"code": code, "message": message, "status": status, "source": source}

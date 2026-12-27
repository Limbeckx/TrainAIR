"""Input-boundary helpers; no I/O, wall clock, or training rules."""

from __future__ import annotations

import math
from datetime import date as _date
from typing import Any


class InputContractError(ValueError):
    pass


def require_mapping(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputContractError(f"{path} must be an object")
    return value


def _require_finite(value: Any, path: str) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise InputContractError(f"{path} must be finite")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            _require_finite(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _require_finite(item, f"{path}[{index}]")


def validate_engine_input_shape(value: dict[str, Any]) -> None:
    """Check the non-negotiable input envelope before planning.

    Full Draft 2020-12 validation is performed by an injected contract validator
    at the application boundary. This structural check keeps the pure core
    usable with already-loaded mappings and catches malformed envelopes early.
    """
    require_mapping(value, "engine_input")
    _require_finite(value, "engine_input")
    for field in ("rider_id", "engine_input_id", "goal", "rule_set_reference"):
        if field not in value:
            raise InputContractError(f"missing required engine input field: {field}")
    goal = require_mapping(value["goal"], "goal")
    reference = require_mapping(value["rule_set_reference"], "rule_set_reference")
    if "fitness_metrics" in value:
        metrics = require_mapping(value["fitness_metrics"], "fitness_metrics")
        ftp_watts = metrics.get("ftp_watts")
        if ftp_watts is not None:
            if isinstance(ftp_watts, bool) or not isinstance(ftp_watts, (int, float)):
                raise InputContractError("fitness_metrics.ftp_watts must be a number")
            try:
                ftp_numeric = float(ftp_watts)
            except OverflowError as error:
                raise InputContractError("fitness_metrics.ftp_watts is outside the supported numeric range") from error
            if not math.isfinite(ftp_numeric) or ftp_numeric <= 0:
                raise InputContractError("fitness_metrics.ftp_watts must be a positive finite number")
        for field in ("ftp_source", "ftp_method"):
            if field in metrics and (not isinstance(metrics[field], str) or not metrics[field]):
                raise InputContractError(f"fitness_metrics.{field} must be a non-empty string")
        if "ftp_date" in metrics:
            ftp_date = metrics["ftp_date"]
            if not isinstance(ftp_date, str):
                raise InputContractError("fitness_metrics.ftp_date must be an ISO date string")
            try:
                _date.fromisoformat(ftp_date)
            except ValueError as error:
                raise InputContractError("fitness_metrics.ftp_date must be a valid ISO date") from error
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

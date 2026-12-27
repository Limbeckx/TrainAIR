"""Explicit zone-boundary policies supplied by versioned rule fixtures.

No zone ranges or session-intent rules are embedded in this module. Missing
ranges and overlaps are errors; the core never interpolates them.
"""

from __future__ import annotations

import math
from typing import Any


class ZoneBoundaryError(ValueError):
    pass


def _number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ZoneBoundaryError(f"{label} must be a number")
    try:
        numeric = float(value)
    except OverflowError as error:
        raise ZoneBoundaryError(f"{label} is outside the supported numeric range") from error
    if not math.isfinite(numeric):
        raise ZoneBoundaryError(f"{label} must be finite")
    return numeric


def classify_power_fraction(fraction: float, policy: dict[str, Any]) -> dict[str, Any]:
    """Classify a power fraction using an explicit, versioned policy object."""
    if not isinstance(policy, dict):
        raise ZoneBoundaryError("zone boundary policy must be an object")
    if policy.get("gap_policy") != "reject" or policy.get("overlap_policy") != "reject":
        raise ZoneBoundaryError("boundary policy must reject gaps and overlaps")
    ranges = policy.get("ranges")
    if not isinstance(ranges, list) or not ranges:
        raise ZoneBoundaryError("boundary policy has no explicit ranges")
    value = _number(fraction, "power fraction")
    if value < 0:
        raise ZoneBoundaryError("power fraction must be non-negative")
    matches = []
    for item in ranges:
        if not isinstance(item, dict):
            raise ZoneBoundaryError("each zone range must be an object")
        zone = item.get("zone")
        label = item.get("label")
        if isinstance(zone, bool) or not isinstance(zone, int) or not isinstance(label, str) or not label:
            raise ZoneBoundaryError("each zone range requires an integer zone and label")
        low = _number(item.get("low"), "zone low boundary")
        high = _number(item["high"], "zone high boundary") if "high" in item else None
        if high is not None and high < low:
            raise ZoneBoundaryError("zone high boundary is below its low boundary")
        if value >= low and (high is None or value <= high):
            matches.append((zone, label, low, high))
    if not matches:
        raise ZoneBoundaryError(f"power fraction {fraction} falls in a boundary gap")
    if len(matches) > 1:
        raise ZoneBoundaryError(f"power fraction {fraction} falls in overlapping boundaries")
    zone, label, low, high = matches[0]
    result: dict[str, Any] = {
        "zone": zone,
        "label": label,
        "low": low,
        "policy_id": policy.get("id", "unspecified"),
        "session_intent": "unspecified",
    }
    if high is not None:
        result["high"] = high
    return result

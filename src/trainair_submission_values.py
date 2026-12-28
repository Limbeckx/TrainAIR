"""Shared resolution of rider-confirmed effective onboarding values.

This helper is intentionally dependency-light so both the onboarding adapter
and the scheduling boundary can reuse one implementation of correction/removal
semantics without importing each other.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

CONTROL_FIELDS = frozenset({"removed_fields", "adult_confirmed"})


class OnboardingMappingError(ValueError):
    """Raised when a submission cannot be mapped without silent repair."""

    def __init__(self, diagnostics: list[dict[str, Any]]):
        self.diagnostics = sorted(diagnostics, key=lambda item: (item["code"], item["message"]))
        details = "; ".join(f"{item['code']}: {item['message']}" for item in self.diagnostics)
        super().__init__(details)


def _diagnostic(
    code: str,
    message: str,
    *,
    status: str = "proposed",
    source: str = "trainair_onboarding",
) -> dict[str, Any]:
    return {"code": code, "message": message, "status": status, "source": source}


def _fail(*diagnostics: dict[str, Any]) -> OnboardingMappingError:
    return OnboardingMappingError(list(diagnostics))


def effective_onboarding_values(submission: Any) -> dict[str, Any]:
    """Return a copy of the rider-confirmed effective submission values."""
    if not isinstance(submission, dict):
        raise _fail(_diagnostic(
            "SUBMISSION_NOT_OBJECT",
            "onboarding submission must be a JSON object",
            source="onboarding-submission.schema.json",
        ))
    imported = submission.get("imported_values")
    corrections = submission.get("rider_corrections")
    if not isinstance(imported, dict):
        raise _fail(_diagnostic(
            "IMPORTED_VALUES_REQUIRED",
            "imported_values must be a JSON object",
            source="onboarding-submission.schema.json",
        ))
    if not isinstance(corrections, dict):
        raise _fail(_diagnostic(
            "RIDER_CORRECTIONS_REQUIRED",
            "rider_corrections must be a JSON object",
            source="onboarding-submission.schema.json",
        ))

    removed_raw = corrections.get("removed_fields", [])
    if not isinstance(removed_raw, list) or any(
        not isinstance(field, str) or not field for field in removed_raw
    ):
        raise _fail(_diagnostic(
            "INVALID_REMOVED_FIELDS",
            "rider_corrections.removed_fields must be an array of non-empty field names",
            source="onboarding-submission.schema.json",
        ))
    removed = set(removed_raw)
    if removed & CONTROL_FIELDS:
        raise _fail(_diagnostic(
            "REMOVED_CONTROL_FIELD",
            "removed_fields cannot contain control keys: "
            + ", ".join(sorted(removed & CONTROL_FIELDS)),
            source="US-004",
        ))

    corrected_fields = {field for field in corrections if field not in CONTROL_FIELDS}
    conflicts = sorted(removed & corrected_fields)
    if conflicts:
        raise _fail(_diagnostic(
            "REMOVED_FIELD_ALSO_CORRECTED",
            "field cannot be both removed and corrected: " + ", ".join(conflicts),
            source="US-004",
        ))
    unknown_removals = sorted(field for field in removed if field not in imported)
    if unknown_removals:
        raise _fail(_diagnostic(
            "REMOVED_FIELD_NOT_IMPORTED",
            "removed_fields names an absent imported field: " + ", ".join(unknown_removals),
            source="US-004",
        ))

    effective = deepcopy(imported)
    for field in removed:
        effective.pop(field, None)
    for field, value in corrections.items():
        if field in CONTROL_FIELDS:
            continue
        effective[field] = deepcopy(value)
    for field in CONTROL_FIELDS:
        effective.pop(field, None)
    return effective

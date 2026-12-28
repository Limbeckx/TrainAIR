"""Application scheduling boundary for approved availability contracts.

This module lives outside the pure engine core. It validates the active
planning-request (0.4.0) and scheduling-result (0.2.0) contracts, evaluates
hard/soft scheduling constraints, returns competing soft-placement alternatives,
and applies fail-closed duration and engine-contract gates. Scheduling is
day-level only (civil dates/weekdays); no clock time or IANA timezone is stored
or evaluated.

Only explicitly synthetic/test-only rule fixtures can exercise candidate-slot
mechanics through :func:`run_synthetic_scheduling_mechanics`. Production
scheduling approval and the future resolved-slot engine-input contract do not
exist, so no runtime function can return ``ready_for_engine`` or generate
engine sessions/workouts/plan IDs.
"""

from __future__ import annotations

from copy import deepcopy
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import math
import re
from typing import Any

from trainair_contracts import make_contract_validators, make_rule_set_validator
from trainair_engine import deterministic_id
from trainair_engine.canonical import canonical_hash
from trainair_engine.rules import RuleSetError, sessions_for_experience, validate_rule_set

SOURCE = "trainair_scheduling"
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
TIMESTAMP_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z$")

STATUS_BLOCKED = "blocked"
STATUS_CONFIRMATION_REQUIRED = "confirmation_required"
STATUS_READY = "ready_for_engine"

APPROVAL_APPROVED = "approved"
APPROVAL_TEST_ONLY = "test-only"
APPROVAL_UNAPPROVED = "unapproved"

ACTION_ADJUST = "adjust_schedule"
ACTION_CONFIRM = "explicit_confirmation"
ACTION_SELECT = "select_alternative"
ACTION_RESOLVE = "resolve_blocking_condition"

KIND_HARD = "hard_constraint"
KIND_SOFT = "soft_conflict"
KIND_OUTSIDE = "outside_weekday_target"
KIND_OUTSIDE_AND_TOO_SHORT = "outside_weekday_target_and_too_short_window"
KIND_DURATION = "planned_session_duration_unavailable"
KIND_ASSESSMENT = "assessment_placeholder_unavailable"
KIND_ENGINE_GATE = "resolved_slot_engine_contract_unavailable"

ENGINE_GATE_REASON = "RESOLVED_SLOT_ENGINE_INPUT_CONTRACT_NOT_APPROVED"
ENGINE_GATE_MESSAGE = (
    "Scheduling mechanics are synthetic/test-only and ready_for_engine is unreachable in runtime "
    "until a separate resolved-slot engine-input contract is approved; no engine plan, sessions, "
    "or workouts were generated."
)


def planned_session_templates(
    planning_request: dict[str, Any],
    rule_set: dict[str, Any],
    *,
    duration_minutes: int,
    identity_seed: str | None = None,
) -> list[dict[str, Any]]:
    """Return stable planned-session identities and template identity metadata.

    Template index is the zero-based index in the structured-experience-filtered
    session-template list used by the scheduling boundary. Session identity is
    the same deterministic ``session_key`` formula the scheduler uses.
    """
    experience = planning_request["structured_experience"]
    seed = identity_seed or planning_request["request_id"]
    prototype = rule_set["rules"]["prototype"]
    specs = sessions_for_experience(prototype["synthetic_plan"], experience)
    templates: list[dict[str, Any]] = []
    for index, spec in enumerate(specs):
        week = spec["week"]
        family = spec["family"]
        variant = spec.get("variant", "")
        session_key = deterministic_id(
            "planned-session", seed, experience, week, family, variant, duration_minutes, index
        )
        templates.append({
            "session_key": session_key,
            "week": week,
            "family": family,
            "variant": variant,
            "template_index": index,
            "duration_minutes": duration_minutes,
        })
    return templates


def diagnostic(
    code: str,
    message: str,
    *,
    status: str = "open",
    source: str = SOURCE,
    fields: list[str] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {"code": code, "message": message, "status": status, "source": source}
    if fields is not None:
        item["fields"] = list(fields)
    return item


class SchedulingValidationError(ValueError):
    """Raised when planning/scheduling input fails application validation."""

    __test__ = False

    def __init__(self, diagnostics: list[dict[str, Any]]):
        self.diagnostics = sorted(diagnostics, key=lambda item: (item["code"], item["message"]))
        details = "; ".join(f"{item['code']}: {item['message']}" for item in self.diagnostics)
        super().__init__(details)


class SyntheticSchedulingError(ValueError):
    """Raised when the named synthetic mechanics API receives non-test inputs."""

    __test__ = False


@dataclass(frozen=True)
class _DurationInfo:
    actual_approval: str
    approval_status: str | None
    duration_minutes: int | None
    duration_rule_status: str | None
    issue_reason: str | None = None
    issue_message: str | None = None


def _fail(code: str, message: str, *, status: str = "open", fields: list[str] | None = None) -> None:
    raise SchedulingValidationError([diagnostic(code, message, status=status, fields=fields)])


def _schema_messages(validator: Any, value: Any) -> list[str]:
    errors = sorted(validator.iter_errors(value), key=lambda error: (list(error.absolute_path), error.message))
    return [f"{list(error.absolute_path)}: {error.message}" for error in errors]


def _require_schema(validator: Any, value: Any, code: str, label: str) -> None:
    messages = _schema_messages(validator, value)
    if messages:
        _fail(code, f"{label} failed contract validation: {'; '.join(messages)}", fields=messages)


def _get_validators(validators: dict[str, Any] | None) -> dict[str, Any]:
    available = validators if validators is not None else make_contract_validators()
    required = {"planning-request", "scheduling-result", "onboarding-submission", "engine-rule-set"}
    missing = required - set(available)
    if missing:
        raise ValueError(f"missing scheduling validators: {sorted(missing)}")
    return available


def _assert_finite(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            _assert_finite(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _assert_finite(item, f"{path}[{index}]")
    elif isinstance(value, float) and not math.isfinite(value):
        _fail("NON_FINITE_NUMBER", f"non-finite numeric value at {path}", fields=[path])


def _parse_date(value: Any, field: str) -> date:
    if not isinstance(value, str):
        _fail("INVALID_DATE", f"{field} must be an ISO date string", fields=[field])
    try:
        return date.fromisoformat(value)
    except ValueError:
        _fail("INVALID_DATE", f"{field} must be a valid ISO YYYY-MM-DD date", fields=[field])
        raise AssertionError("unreachable")


def _parse_timestamp(value: Any, field: str) -> None:
    if not isinstance(value, str) or not TIMESTAMP_RE.match(value):
        _fail("INVALID_TIMESTAMP", f"{field} must be a UTC ISO timestamp ending in Z", fields=[field])
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _fail("INVALID_TIMESTAMP", f"{field} is not a valid timestamp", fields=[field])


def _validate_planning_request(request: Any, validators: dict[str, Any]) -> None:
    _assert_finite(request)
    _require_schema(
        validators["planning-request"], request, "PLANNING_REQUEST_SCHEMA_INVALID", "planning request"
    )
    _parse_date(request["plan_start_date"], "plan_start_date")
    for index, item in enumerate(request["hard_constraints"]["blocked_dates"]):
        start = _parse_date(item["start_date"], f"blocked_dates[{index}].start_date")
        end = _parse_date(item["end_date"], f"blocked_dates[{index}].end_date")
        if start > end:
            _fail(
                "BLOCKED_DATE_RANGE_INVALID",
                f"blocked_dates[{index}] start_date {start.isoformat()} is after end_date {end.isoformat()}",
                fields=[f"blocked_dates[{index}]"],
            )
    _parse_timestamp(request["confirmed_at"], "confirmed_at")


def _validate_preserved_submission(submission: Any, request: dict[str, Any], validators: dict[str, Any]) -> dict[str, Any]:
    _require_schema(
        validators["onboarding-submission"], submission, "SOURCE_SUBMISSION_SCHEMA_INVALID", "preserved source submission"
    )
    if submission.get("submission_status") != "confirmed":
        _fail(
            "SOURCE_SUBMISSION_NOT_CONFIRMED",
            "preserved source submission must be confirmed and explicitly reconfirmed by the planning request",
            fields=["submission_status"],
        )
    if not isinstance(submission.get("confirmed_at"), str):
        _fail("SOURCE_SUBMISSION_NOT_CONFIRMED", "preserved source submission is missing confirmed_at", fields=["confirmed_at"])
    _parse_timestamp(submission["confirmed_at"], "source_submission.confirmed_at")
    if submission["submission_id"] != request["source_submission_id"]:
        _fail(
            "SOURCE_SUBMISSION_MISMATCH",
            "planning request source_submission_id does not match the preserved source submission",
            fields=["source_submission_id"],
        )
    if submission["rider_id"] != request["rider_id"]:
        _fail("SOURCE_SUBMISSION_MISMATCH", "planning request rider_id does not match the preserved source submission", fields=["rider_id"])
    corrections = submission.get("rider_corrections") or {}
    imported = submission.get("imported_values") or {}
    removed = set(corrections.get("removed_fields") or [])
    if "structured_experience" in removed:
        actual_experience = None
    elif "structured_experience" in corrections:
        actual_experience = corrections["structured_experience"]
    else:
        actual_experience = imported.get("structured_experience")
    expected_experience = request.get("structured_experience")
    if expected_experience != actual_experience:
        _fail(
            "PLANNING_REQUEST_SUBMISSION_MISMATCH",
            "planning request structured_experience must match the confirmed onboarding submission effective value",
            fields=["structured_experience"],
        )
    return deepcopy(submission)


def _normalize_rider_decisions(decisions: Any) -> list[dict[str, Any]]:
    if not isinstance(decisions, dict):
        _fail("RIDER_DECISIONS_INVALID", "rider_decisions must be an explicit object containing confirmations")
    extra = set(decisions) - {"confirmations"}
    if extra:
        _fail("RIDER_DECISIONS_INVALID", f"rider_decisions has unsupported fields: {sorted(extra)}", fields=sorted(extra))
    if "confirmations" not in decisions or not isinstance(decisions["confirmations"], list):
        _fail("RIDER_DECISIONS_INVALID", "rider_decisions.confirmations must be an explicit list", fields=["confirmations"])
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    allowed = {
        "conflict_id", "status", "explicit_rider_confirmation", "confirmed_at", "selected_alternative_id"
    }
    for index, item in enumerate(decisions["confirmations"]):
        path = f"confirmations[{index}]"
        if not isinstance(item, dict) or set(item) - allowed:
            _fail("RIDER_DECISIONS_INVALID", f"{path} must be an object with supported decision fields", fields=[path])
        if not isinstance(item.get("conflict_id"), str) or not UUID_RE.match(item["conflict_id"]):
            _fail("RIDER_DECISIONS_INVALID", f"{path}.conflict_id must be a synthetic UUID", fields=[path])
        conflict_id = item["conflict_id"]
        if conflict_id in seen:
            _fail("DUPLICATE_RIDER_DECISION", f"duplicate rider decision for conflict {conflict_id}", fields=[path])
        seen.add(conflict_id)
        status = item.get("status")
        if status not in {"pending", "confirmed", "declined"}:
            _fail("RIDER_DECISIONS_INVALID", f"{path}.status must be pending, confirmed, or declined", fields=[path])
        explicit = item.get("explicit_rider_confirmation")
        if not isinstance(explicit, bool):
            _fail("RIDER_DECISIONS_INVALID", f"{path}.explicit_rider_confirmation must be boolean", fields=[path])
        if status == "confirmed":
            if explicit is not True:
                _fail("RIDER_DECISIONS_INVALID", f"{path} confirmed decision requires explicit_rider_confirmation=true", fields=[path])
            if "confirmed_at" not in item:
                _fail("RIDER_DECISIONS_INVALID", f"{path} confirmed decision requires confirmed_at", fields=[path])
            _parse_timestamp(item["confirmed_at"], f"{path}.confirmed_at")
        else:
            if explicit is not False:
                _fail("RIDER_DECISIONS_INVALID", f"{path} {status} decision requires explicit_rider_confirmation=false", fields=[path])
            if "confirmed_at" in item:
                _fail("RIDER_DECISIONS_INVALID", f"{path} {status} decision must not include confirmed_at", fields=[path])
        if "selected_alternative_id" in item:
            if not isinstance(item["selected_alternative_id"], str) or not UUID_RE.match(item["selected_alternative_id"]):
                _fail("RIDER_DECISIONS_INVALID", f"{path}.selected_alternative_id must be a synthetic UUID", fields=[path])
            if status != "confirmed":
                _fail("RIDER_DECISIONS_INVALID", f"{path} selected_alternative_id requires a confirmed decision", fields=[path])
        normalized.append(deepcopy(item))
    return sorted(normalized, key=lambda item: item["conflict_id"])


def _strip_notes(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _strip_notes(item)
            for key, item in value.items()
            if not key.lower().endswith("notes") and key.lower() != "notes"
        }
    if isinstance(value, list):
        return [_strip_notes(item) for item in value]
    return value


def _rule_reference(rule_set: Any) -> dict[str, str]:
    if not isinstance(rule_set, dict):
        _fail("RULE_SET_SCHEMA_INVALID", "rule set must be an explicit JSON object")
    rule_set_id = rule_set.get("rule_set_id")
    version = rule_set.get("version")
    content_hash = rule_set.get("content_hash")
    if not isinstance(rule_set_id, str) or not UUID_RE.match(rule_set_id):
        _fail("RULE_SET_SCHEMA_INVALID", "rule set requires a synthetic UUID rule_set_id", fields=["rule_set_id"])
    if not isinstance(version, str) or not version:
        _fail("RULE_SET_SCHEMA_INVALID", "rule set requires a non-empty version", fields=["version"])
    if not isinstance(content_hash, str) or not HASH_RE.match(content_hash):
        _fail("RULE_SET_SCHEMA_INVALID", "rule set requires a sha256 content_hash", fields=["content_hash"])
    return {"rule_set_id": rule_set_id, "rule_set_version": version, "content_hash": content_hash}


def _duration_value(value: Any) -> tuple[int | None, str | None, str | None]:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None, "DURATION_VALUE_MISSING", "session_duration_minutes value is missing or non-numeric."
    if isinstance(value, int):
        if abs(value) > 2**53:
            return None, "DURATION_VALUE_INVALID", "session_duration_minutes value is outside the finite supported range."
        number = float(value)
    else:
        number = value
    if not math.isfinite(number):
        return None, "DURATION_VALUE_NON_FINITE", "session_duration_minutes value is non-finite."
    if number <= 0:
        return None, "DURATION_VALUE_NON_POSITIVE", "session_duration_minutes value must be positive."
    if not number.is_integer():
        return None, "DURATION_VALUE_INVALID", "session_duration_minutes must be a whole number of minutes."
    return int(number), None, None


def _duration_info(rule_set: dict[str, Any], *, allow_test_only: bool) -> _DurationInfo:
    rules = rule_set.get("rules") if isinstance(rule_set.get("rules"), dict) else {}
    prototype = rules.get("prototype") if isinstance(rules.get("prototype"), dict) else {}
    is_test_only = (
        rule_set.get("synthetic") is True
        and rule_set.get("validation_status") == "test_only_complete"
        and prototype.get("activation") == "test_only"
    )
    is_approved = (
        rule_set.get("synthetic") is False
        and rule_set.get("validation_status") == "production_approved"
        and prototype.get("status") == "confirmed"
        and prototype.get("activation") == "production_approved"
    )
    actual = APPROVAL_APPROVED if is_approved else (APPROVAL_TEST_ONLY if is_test_only else APPROVAL_UNAPPROVED)
    if actual == APPROVAL_UNAPPROVED:
        return _DurationInfo(actual, None, None, None, "DURATION_RULE_NOT_APPROVED", "No approved planned session-duration source is available.")
    if actual == APPROVAL_TEST_ONLY and not allow_test_only:
        return _DurationInfo(
            actual, None, None, None, "DURATION_RULE_NOT_APPROVED_FOR_RUNTIME",
            "Test-only planned durations are quarantined to the named synthetic scheduling mechanics API.",
        )
    numeric_rules = prototype.get("required_numeric_rules") if isinstance(prototype.get("required_numeric_rules"), dict) else {}
    duration_rule = numeric_rules.get("session_duration_minutes")
    expected_status = "test-only" if actual == APPROVAL_TEST_ONLY else "confirmed"
    if not isinstance(duration_rule, dict):
        return _DurationInfo(actual, None, None, None, "DURATION_RULE_MISSING", "session_duration_minutes rule is missing.")
    if duration_rule.get("status") != expected_status:
        return _DurationInfo(
            actual, None, None, None, "DURATION_RULE_UNRESOLVED_OR_UNAPPROVED",
            f"session_duration_minutes status {duration_rule.get('status')!r} is not usable ({expected_status} required).",
        )
    value = duration_rule.get("value")
    duration_minutes, value_error, value_message = _duration_value(value)
    if value_error is not None:
        return _DurationInfo(actual, None, None, None, value_error, value_message)
    assert duration_minutes is not None
    specs = prototype.get("synthetic_plan")
    if not isinstance(specs, list) or not specs:
        return _DurationInfo(actual, None, None, None, "PLANNED_SESSIONS_UNAVAILABLE", "No planned session prescription source is available.")
    for index, spec in enumerate(specs):
        if not isinstance(spec, dict):
            return _DurationInfo(actual, None, None, None, "PLANNED_SESSION_DURATION_MISSING", f"planned session {index} is not an object.")
        spec_duration, spec_error, spec_message = _duration_value(spec.get("duration_minutes"))
        if spec_error is not None:
            reason = "PLANNED_SESSION_DURATION_MISSING" if spec_error == "DURATION_VALUE_MISSING" else "PLANNED_SESSION_DURATION_INVALID"
            return _DurationInfo(actual, None, None, None, reason, f"planned session {index}: {spec_message}")
        if spec_duration != duration_minutes:
            return _DurationInfo(actual, None, None, None, "PLANNED_SESSION_DURATION_MISMATCH", f"planned session {index} duration does not match session_duration_minutes.")
    return _DurationInfo(actual, actual, duration_minutes, expected_status)


def _validate_rule_set_full(rule_set: dict[str, Any], validators: dict[str, Any]) -> None:
    for validator, label in (
        (validators["engine-rule-set"], "engine-rule-set contract"),
        (make_rule_set_validator(), "rule-set.schema.json"),
    ):
        messages = _schema_messages(validator, rule_set)
        if messages:
            _fail("RULE_SET_SCHEMA_INVALID", f"rule set failed {label}: {'; '.join(messages)}")
    try:
        validate_rule_set(rule_set)
    except RuleSetError as error:
        _fail("RULE_SET_INVALID", f"rule set failed structural validation: {error}")
    try:
        expected_hash = canonical_hash(rule_set)
    except ValueError as error:
        _fail("RULE_SET_INVALID", f"rule set cannot be canonicalized: {error}")
        raise AssertionError("unreachable")
    if rule_set.get("content_hash") != expected_hash:
        _fail("RULE_SET_CONTENT_HASH_INVALID", "rule set stored content_hash does not match canonical rule content")


def _make_conflict(
    request_id: str,
    kind: str,
    reason_code: str,
    message: str,
    *,
    blocks_scheduling: bool,
    rider_action: str,
    requires_explicit_rider_confirmation: bool,
    requires_alternative_selection: bool,
    planned_session_key: str | None = None,
    date_value: str | None = None,
    weekday: str | None = None,
    alternative_id: str | None = None,
    week: int | None = None,
) -> dict[str, Any]:
    conflict_id = deterministic_id(
        "scheduling-conflict",
        request_id,
        kind,
        reason_code,
        planned_session_key or "",
        date_value or "",
        alternative_id or "",
        str(week) if week is not None else "",
    )
    conflict: dict[str, Any] = {
        "conflict_id": conflict_id,
        "kind": kind,
        "blocks_scheduling": blocks_scheduling,
        "rider_action": rider_action,
        "requires_explicit_rider_confirmation": requires_explicit_rider_confirmation,
        "requires_alternative_selection": requires_alternative_selection,
        "reason_code": reason_code,
        "message": message,
    }
    if planned_session_key is not None:
        conflict["planned_session_key"] = planned_session_key
    if date_value is not None:
        conflict["date"] = date_value
    if weekday is not None:
        conflict["weekday"] = weekday
    if alternative_id is not None:
        conflict["alternative_id"] = alternative_id
    if week is not None:
        conflict["week"] = week
    return conflict


def _confirmation_for(
    conflict: dict[str, Any],
    decisions_by_id: dict[str, dict[str, Any]],
    consumed: set[str],
    *,
    selection_alternative_ids: set[str] | None = None,
) -> dict[str, Any]:
    conflict_id = conflict["conflict_id"]
    decision = decisions_by_id.get(conflict_id)
    if decision is not None:
        consumed.add(conflict_id)
    status = decision["status"] if decision is not None else "pending"
    explicit = decision["explicit_rider_confirmation"] if decision is not None else False
    confirmation: dict[str, Any] = {
        "confirmation_id": deterministic_id("scheduling-confirmation", conflict_id),
        "conflict_id": conflict_id,
        "status": status,
        "explicit_rider_confirmation": explicit,
    }
    if decision is not None and status == "confirmed":
        confirmation["confirmed_at"] = decision["confirmed_at"]
        selected = decision.get("selected_alternative_id")
        if conflict["requires_alternative_selection"]:
            if selected is None or selection_alternative_ids is None or selected not in selection_alternative_ids:
                _fail(
                    "RIDER_DECISION_REFERENCE_INVALID",
                    "confirmed selection decision requires selected_alternative_id belonging to the session",
                    fields=[conflict_id],
                )
            confirmation["selected_alternative_id"] = selected
        elif selected is not None:
            _fail(
                "RIDER_DECISION_REFERENCE_INVALID",
                "selected_alternative_id is only valid for an alternative-selection conflict",
                fields=[conflict_id],
            )
    elif decision is not None and conflict["requires_alternative_selection"] and "selected_alternative_id" in decision:
        _fail(
            "RIDER_DECISION_REFERENCE_INVALID",
            "selected_alternative_id requires a confirmed selection decision",
            fields=[conflict_id],
        )
    return confirmation


def _base_result(
    request: dict[str, Any],
    rule_reference: dict[str, str],
    approval_status: str,
    input_hash: str,
    *,
    synthetic: bool,
) -> dict[str, Any]:
    return {
        "result_version": "0.2.0",
        "result_id": deterministic_id("scheduling-result", input_hash),
        "request_id": request["request_id"],
        "rider_id": request["rider_id"],
        "source_submission_id": request["source_submission_id"],
        "plan_start_date": request["plan_start_date"],
        "input_hash": input_hash,
        "synthetic": synthetic,
        "test_only": synthetic,
        "status": STATUS_BLOCKED,
        "rule_set_reference": {**rule_reference, "approval_status": approval_status},
        "conflicts": [],
        "confirmations": [],
        "placement_alternatives": [],
        "planned_slots": [],
    }


def _validate_result_schema(result: dict[str, Any], validators: dict[str, Any]) -> None:
    _require_schema(
        validators["scheduling-result"], result, "SCHEDULING_RESULT_SCHEMA_INVALID", "scheduling result"
    )


def _is_blocked(day: date, blocked_ranges: list[tuple[date, date]]) -> bool:
    return any(start <= day <= end for start, end in blocked_ranges)


def _weekday_label(day: date) -> str:
    return WEEKDAYS[day.weekday()]


def _evaluate_scheduling(
    planning_request: dict[str, Any],
    preserved_submission: dict[str, Any],
    rule_set: dict[str, Any],
    rider_decisions: dict[str, Any],
    *,
    allow_test_only: bool,
    validators: dict[str, Any] | None = None,
    identity_seed: str | None = None,
) -> dict[str, Any]:
    available_validators = _get_validators(validators)
    _validate_planning_request(planning_request, available_validators)
    preserved = _validate_preserved_submission(preserved_submission, planning_request, available_validators)
    decisions = _normalize_rider_decisions(rider_decisions)
    decisions_by_id = {item["conflict_id"]: item for item in decisions}
    rule_ref = _rule_reference(rule_set)
    input_payload = {
        "planning_request": planning_request,
        "preserved_submission": _strip_notes(preserved),
        "rule_set_reference": rule_ref,
        "rider_decisions": decisions,
    }
    try:
        input_hash = canonical_hash(input_payload)
    except ValueError as error:
        _fail("NON_FINITE_NUMBER", f"scheduling input cannot be canonicalized: {error}")
        raise AssertionError("unreachable")
    synthetic = bool(allow_test_only or rule_set.get("synthetic") is True)
    duration = _duration_info(rule_set, allow_test_only=allow_test_only)
    result = _base_result(
        planning_request,
        rule_ref,
        duration.actual_approval,
        input_hash,
        synthetic=synthetic,
    )
    if duration.issue_reason is not None:
        if decisions_by_id:
            _fail("UNKNOWN_CONFLICT_REFERENCE", "rider decision references a conflict that was not produced")
        result["conflicts"] = [_make_conflict(
            planning_request["request_id"],
            KIND_DURATION,
            duration.issue_reason,
            duration.issue_message or "Planned session duration is unavailable.",
            blocks_scheduling=True,
            rider_action=ACTION_RESOLVE,
            requires_explicit_rider_confirmation=False,
            requires_alternative_selection=False,
        )]
        _validate_result_schema(result, available_validators)
        return result

    _validate_rule_set_full(rule_set, available_validators)
    prototype = rule_set["rules"]["prototype"]
    duration_minutes = duration.duration_minutes
    assert duration_minutes is not None
    duration_source = {
        "rule_set_id": rule_set["rule_set_id"],
        "rule_set_version": rule_set["version"],
        "content_hash": rule_set["content_hash"],
        "approval_status": duration.approval_status,
        "duration_rule": "session_duration_minutes",
        "duration_rule_status": duration.duration_rule_status,
    }

    # Assessment placeholders must be represented explicitly; count them, never invent protocols/durations.
    assessments = prototype.get("assessments")
    assessment_weeks: list[int] = []
    assessment_valid = isinstance(assessments, list) and len(assessments) == 2
    if assessment_valid:
        timings = []
        for item in assessments:
            if not isinstance(item, dict) or item.get("placeholder") is not True or item.get("timing") not in {"start", "week_8"}:
                assessment_valid = False
                break
            timings.append(item["timing"])
            assessment_weeks.append(1 if item["timing"] == "start" else 8)
        assessment_valid = assessment_valid and sorted(timings) == ["start", "week_8"]
    if not assessment_valid:
        if decisions_by_id:
            _fail("UNKNOWN_CONFLICT_REFERENCE", "rider decision references a conflict that was not produced")
        result["conflicts"] = [_make_conflict(
            planning_request["request_id"],
            KIND_ASSESSMENT,
            "ASSESSMENT_PLACEHOLDER_REPRESENTATION_UNAVAILABLE",
            "Start/week-8 FTP assessment placeholders are not represented; refusing to invent protocols or durations.",
            blocks_scheduling=True,
            rider_action=ACTION_RESOLVE,
            requires_explicit_rider_confirmation=False,
            requires_alternative_selection=False,
        )]
        _validate_result_schema(result, available_validators)
        return result

    hard_conflicts: list[dict[str, Any]] = []
    request_id = planning_request["request_id"]
    # Session/alternative identity is derived from a per-plan identity seed.
    # New plans use their request_id (preserving pre-existing IDs); adjustments
    # pass the seed inherited from the version being superseded so an unchanged
    # session/placement keeps the same identity across versions.
    session_identity_seed = identity_seed or request_id
    hard_constraints = planning_request["hard_constraints"]
    soft = planning_request["soft_preferences"]
    targets = soft["weekday_targets"]
    long_ride_day = hard_constraints["long_ride_day"]
    max_sessions = hard_constraints["max_sessions_per_week"]
    indoor_setup = hard_constraints["equipment_capabilities"]["indoor_setup"]
    environment_preference = soft["indoor_outdoor_preference"]
    experience = planning_request["structured_experience"]
    available_weekdays = {day for day, minutes in targets.items() if minutes > 0}

    if environment_preference == "indoor" and indoor_setup is False:
        hard_conflicts.append(_make_conflict(
            request_id,
            KIND_HARD,
            "INDOOR_EQUIPMENT_UNAVAILABLE",
            "Indoor sessions cannot be prescribed when indoor_setup is false.",
            blocks_scheduling=True,
            rider_action=ACTION_ADJUST,
            requires_explicit_rider_confirmation=False,
            requires_alternative_selection=False,
        ))

    if not available_weekdays:
        hard_conflicts.append(_make_conflict(
            request_id,
            KIND_HARD,
            "NO_AVAILABLE_DAYS",
            "No weekday has positive available minutes; unchecked days are unavailable and no session can be placed.",
            blocks_scheduling=True,
            rider_action=ACTION_ADJUST,
            requires_explicit_rider_confirmation=False,
            requires_alternative_selection=False,
        ))

    specs = sessions_for_experience(prototype["synthetic_plan"], experience)
    if not specs:
        if decisions_by_id:
            _fail("UNKNOWN_CONFLICT_REFERENCE", "rider decision references a conflict that was not produced")
        result["status"] = STATUS_BLOCKED
        result["conflicts"] = [_make_conflict(
            request_id,
            KIND_HARD,
            "STRUCTURED_EXPERIENCE_TEMPLATES_UNAVAILABLE",
            f"No session templates are available for structured experience {experience!r}.",
            blocks_scheduling=True,
            rider_action=ACTION_RESOLVE,
            requires_explicit_rider_confirmation=False,
            requires_alternative_selection=False,
        )]
        _validate_result_schema(result, available_validators)
        return result
    planned_sessions = [
        {
            "session_key": template["session_key"],
            "week": template["week"],
            "family": template["family"],
            "variant": template["variant"],
            "duration_minutes": duration_minutes,
            "index": template["template_index"],
        }
        for template in planned_session_templates(
            planning_request,
            rule_set,
            duration_minutes=duration_minutes,
            identity_seed=session_identity_seed,
        )
    ]
    planned_sessions.sort(key=lambda item: (item["week"], item["family"], item["variant"], item["index"]))

    session_counts = Counter(item["week"] for item in planned_sessions)
    placeholder_counts = Counter(assessment_weeks)
    for week in sorted(set(session_counts) | set(placeholder_counts)):
        total = session_counts[week] + placeholder_counts[week]
        if total > max_sessions:
            hard_conflicts.append(_make_conflict(
                request_id,
                KIND_HARD,
                "SESSION_CAP_EXCEEDED",
                f"Week {week} needs {total} sessions including {max(0, placeholder_counts[week])} assessment placeholder(s), exceeding max_sessions_per_week={max_sessions}.",
                blocks_scheduling=True,
                rider_action=ACTION_ADJUST,
                requires_explicit_rider_confirmation=False,
                requires_alternative_selection=False,
                week=week,
            ))

    long_weeks = Counter(item["week"] for item in planned_sessions if item["family"] == "long_endurance")
    for week, count in sorted(long_weeks.items()):
        if count > 1:
            hard_conflicts.append(_make_conflict(
                request_id,
                KIND_HARD,
                "LONG_RIDE_DAY_CONFLICT",
                f"Week {week} has {count} long-endurance sessions but only one hard long_ride_day.",
                blocks_scheduling=True,
                rider_action=ACTION_ADJUST,
                requires_explicit_rider_confirmation=False,
                requires_alternative_selection=False,
                week=week,
            ))

    plan_start = date.fromisoformat(planning_request["plan_start_date"])
    blocked_ranges = [
        (date.fromisoformat(item["start_date"]), date.fromisoformat(item["end_date"]))
        for item in hard_constraints["blocked_dates"]
    ]
    alternatives_by_session: dict[str, list[dict[str, Any]]] = {}
    environment = (
        "indoor" if environment_preference == "indoor"
        else ("outdoor" if environment_preference == "outdoor" else "unspecified")
    )
    for session in planned_sessions:
        week = session["week"]
        week_start = plan_start + timedelta(days=7 * (week - 1))
        eligible: list[dict[str, Any]] = []
        for offset in range(7):
            day = week_start + timedelta(days=offset)
            weekday = _weekday_label(day)
            blocked = _is_blocked(day, blocked_ranges)
            if weekday not in available_weekdays:
                continue
            if session["family"] == "long_endurance":
                if weekday != long_ride_day or blocked:
                    continue
            else:
                if weekday == long_ride_day or blocked:
                    continue
            day_iso = day.isoformat()
            alternative_id = deterministic_id(
                "scheduling-alternative",
                session_identity_seed,
                session["session_key"],
                day_iso,
                duration_minutes,
                rule_set["content_hash"],
                duration.approval_status,
            )
            eligible.append({
                "alternative_id": alternative_id,
                "session_key": session["session_key"],
                "week": week,
                "scheduled_date": day_iso,
                "weekday": weekday,
                "duration_minutes": duration_minutes,
                "duration_source": deepcopy(duration_source),
                "environment": environment,
                "requires_explicit_rider_confirmation": duration_minutes > targets[weekday],
            })
        if not eligible:
            if session["family"] == "long_endurance" and targets[long_ride_day] <= 0:
                reason = "LONG_RIDE_DAY_UNAVAILABLE"
                message = (
                    "The long-ride day has 0 available minutes (unavailable); no eligible civil date "
                    "remains under daily availability and no silent move is allowed."
                )
            else:
                reason = (
                    "LONG_RIDE_DAY_BLOCKED"
                    if session["family"] == "long_endurance" and long_week_day_is_blocked(
                        week_start, long_ride_day, blocked_ranges
                    )
                    else "BLOCKED_DATE_NO_PLACEMENT"
                )
                message = "No eligible civil date remains for the planned session under hard constraints; no silent move."
            hard_conflicts.append(_make_conflict(
                request_id,
                KIND_HARD,
                reason,
                message,
                blocks_scheduling=True,
                rider_action=ACTION_ADJUST,
                requires_explicit_rider_confirmation=False,
                requires_alternative_selection=False,
                planned_session_key=session["session_key"],
            ))
        alternatives_by_session[session["session_key"]] = eligible

    if hard_conflicts:
        if decisions_by_id:
            _fail("UNKNOWN_CONFLICT_REFERENCE", "rider decision references a conflict that was not produced")
        result["status"] = STATUS_BLOCKED
        result["conflicts"] = hard_conflicts
        _validate_result_schema(result, available_validators)
        return result

    all_alternatives = [
        alternative
        for session in planned_sessions
        for alternative in alternatives_by_session[session["session_key"]]
    ]
    conflicts: list[dict[str, Any]] = []
    confirmations: list[dict[str, Any]] = []
    consumed: set[str] = set()
    chosen_alternatives: dict[str, dict[str, Any]] = {}

    for session in planned_sessions:
        session_key = session["session_key"]
        session_alternatives = alternatives_by_session[session_key]
        if len(session_alternatives) == 1:
            chosen_alternatives[session_key] = session_alternatives[0]
            continue
        conflict = _make_conflict(
            request_id,
            KIND_SOFT,
            "MULTIPLE_SOFT_PLACEMENT_ALTERNATIVES",
            "Multiple soft placement alternatives exist; rider must select one without silent ranking.",
            blocks_scheduling=False,
            rider_action=ACTION_SELECT,
            requires_explicit_rider_confirmation=True,
            requires_alternative_selection=True,
            planned_session_key=session_key,
        )
        conflicts.append(conflict)
        confirmation = _confirmation_for(
            conflict,
            decisions_by_id,
            consumed,
            selection_alternative_ids={item["alternative_id"] for item in session_alternatives},
        )
        confirmations.append(confirmation)
        if confirmation["status"] == "confirmed":
            selected_id = confirmation["selected_alternative_id"]
            chosen_alternatives[session_key] = next(
                item for item in session_alternatives if item["alternative_id"] == selected_id
            )

    for session in planned_sessions:
        session_key = session["session_key"]
        alternative = chosen_alternatives.get(session_key)
        if alternative is None:
            continue
        weekday = alternative["weekday"]
        target_minutes = targets[weekday]
        if duration_minutes <= target_minutes:
            continue
        if target_minutes > 0:
            kind = KIND_OUTSIDE_AND_TOO_SHORT
            reason = "OUTSIDE_WEEKDAY_TARGET_AND_TOO_SHORT_WINDOW"
            message = (
                f"Planned {duration_minutes}-minute session exceeds the {target_minutes}-minute "
                "weekday availability window; explicit rider review/confirmation is required and the session will not be resized or moved silently."
            )
        else:
            kind = KIND_OUTSIDE
            reason = "NO_WEEKDAY_TARGET"
            message = (
                f"Planned {duration_minutes}-minute session is outside the weekday availability target (0 means unavailable); "
                "explicit rider confirmation is required."
            )
        conflict = _make_conflict(
            request_id,
            kind,
            reason,
            message,
            blocks_scheduling=False,
            rider_action=ACTION_CONFIRM,
            requires_explicit_rider_confirmation=True,
            requires_alternative_selection=False,
            planned_session_key=session_key,
            date_value=alternative["scheduled_date"],
            weekday=weekday,
            alternative_id=alternative["alternative_id"],
        )
        conflicts.append(conflict)
        confirmations.append(_confirmation_for(conflict, decisions_by_id, consumed))

    unused = set(decisions_by_id) - consumed
    if unused:
        _fail(
            "UNKNOWN_CONFLICT_REFERENCE",
            f"rider decision references unknown conflict(s): {sorted(unused)}",
            fields=sorted(unused),
        )

    if any(item["status"] != "confirmed" for item in confirmations):
        result["status"] = STATUS_CONFIRMATION_REQUIRED
        result["conflicts"] = conflicts
        result["confirmations"] = confirmations
        result["placement_alternatives"] = all_alternatives
        _validate_result_schema(result, available_validators)
        return result

    # All known mechanics are resolved, but runtime ready_for_engine is gated until
    # production rules and approval gates are resolved. Keep the confirmed placement
    # context on the blocked result so the calendar and draft generator can consume
    # only confirmed placements without making ready_for_engine reachable.
    result["status"] = STATUS_BLOCKED
    result["conflicts"] = [_make_conflict(
        request_id,
        KIND_ENGINE_GATE,
        ENGINE_GATE_REASON,
        ENGINE_GATE_MESSAGE,
        blocks_scheduling=True,
        rider_action=ACTION_RESOLVE,
        requires_explicit_rider_confirmation=False,
        requires_alternative_selection=False,
    )] + conflicts
    result["confirmations"] = confirmations
    result["placement_alternatives"] = all_alternatives
    _validate_result_schema(result, available_validators)
    return result


def long_week_day_is_blocked(week_start: date, long_ride_day: str, blocked_ranges: list[tuple[date, date]]) -> bool:
    target_weekday = WEEKDAYS.index(long_ride_day)
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        if day.weekday() == target_weekday and _is_blocked(day, blocked_ranges):
            return True
    return False


def schedule_planning_request(
    planning_request: dict[str, Any],
    preserved_submission: dict[str, Any],
    rule_set: dict[str, Any],
    rider_decisions: dict[str, Any],
    *,
    validators: dict[str, Any] | None = None,
    identity_seed: str | None = None,
) -> dict[str, Any]:
    """Runtime application scheduling entry point; never returns ready_for_engine.

    Production-approved planned-session durations and a resolved-slot
    engine-input contract are required before ready_for_engine can be reachable.
    """
    result = _evaluate_scheduling(
        planning_request,
        preserved_submission,
        rule_set,
        rider_decisions,
        allow_test_only=False,
        validators=validators,
        identity_seed=identity_seed,
    )
    validate_scheduling_result(
        result,
        planning_request=planning_request,
        preserved_submission=preserved_submission,
        rule_set=rule_set,
        rider_decisions=rider_decisions,
        validators=validators,
    )
    return result


def run_synthetic_scheduling_mechanics(
    planning_request: dict[str, Any],
    preserved_submission: dict[str, Any],
    rule_set: dict[str, Any],
    rider_decisions: dict[str, Any],
    *,
    validators: dict[str, Any] | None = None,
    identity_seed: str | None = None,
) -> dict[str, Any]:
    """Named synthetic/test-only scheduling mechanics wrapper.

    Requires an explicitly complete synthetic test-only rule set, marks results
    synthetic/test_only, never returns ready_for_engine, and never generates
    engine sessions/workouts/plan IDs or actionable output.
    """
    if not isinstance(rule_set, dict) or not (
        rule_set.get("synthetic") is True
        and rule_set.get("validation_status") == "test_only_complete"
        and isinstance(rule_set.get("rules"), dict)
        and isinstance(rule_set["rules"].get("prototype"), dict)
        and rule_set["rules"]["prototype"].get("activation") == "test_only"
    ):
        raise SyntheticSchedulingError(
            "run_synthetic_scheduling_mechanics requires an explicitly complete synthetic test-only rule set"
        )
    result = _evaluate_scheduling(
        planning_request,
        preserved_submission,
        rule_set,
        rider_decisions,
        allow_test_only=True,
        validators=validators,
        identity_seed=identity_seed,
    )
    assert result["synthetic"] is True and result["test_only"] is True
    assert result["status"] != STATUS_READY
    validate_scheduling_result(
        result,
        planning_request=planning_request,
        preserved_submission=preserved_submission,
        rule_set=rule_set,
        rider_decisions=rider_decisions,
        validators=validators,
    )
    return result


def validate_scheduling_result(
    result: dict[str, Any],
    *,
    planning_request: dict[str, Any] | None = None,
    preserved_submission: dict[str, Any] | None = None,
    rule_set: dict[str, Any] | None = None,
    rider_decisions: dict[str, Any] | None = None,
    validators: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate result schema, cross-references, status consistency, and optional inputs."""
    available = _get_validators(validators)
    _validate_result_schema(result, available)
    if result["synthetic"] != result["test_only"]:
        _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "synthetic and test_only must agree")
    conflicts = result["conflicts"]
    confirmations = result["confirmations"]
    alternatives = result["placement_alternatives"]
    slots = result["planned_slots"]
    conflict_by_id = {}
    for item in conflicts:
        cid = item["conflict_id"]
        if cid in conflict_by_id:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"duplicate conflict_id {cid}")
        conflict_by_id[cid] = item
    confirmation_by_conflict = {}
    confirmation_ids: set[str] = set()
    for item in confirmations:
        if item["confirmation_id"] in confirmation_ids:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "duplicate confirmation_id")
        confirmation_ids.add(item["confirmation_id"])
        if item["conflict_id"] not in conflict_by_id:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"confirmation references unknown conflict {item['conflict_id']}")
        if item["conflict_id"] in confirmation_by_conflict:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"duplicate confirmation for conflict {item['conflict_id']}")
        confirmation_by_conflict[item["conflict_id"]] = item
        _parse_timestamp(item["confirmed_at"], "confirmation.confirmed_at") if "confirmed_at" in item else None
        conflict = conflict_by_id[item["conflict_id"]]
        if not (conflict["requires_explicit_rider_confirmation"] or conflict["requires_alternative_selection"]):
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "confirmation attached to a conflict that does not require rider confirmation")
        if item["status"] == "confirmed":
            if item["explicit_rider_confirmation"] is not True or "confirmed_at" not in item:
                _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "confirmed confirmation requires explicit confirmation and timestamp")
            if conflict["requires_alternative_selection"]:
                selected = item.get("selected_alternative_id")
                matching = [
                    alt for alt in alternatives
                    if alt["alternative_id"] == selected
                    and alt["session_key"] == conflict.get("planned_session_key")
                ]
                if selected is None or len(matching) != 1:
                    _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "selected_alternative_id does not reference an alternative for the conflict session")
            elif "selected_alternative_id" in item:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "selected_alternative_id only belongs to an alternative-selection conflict")
        elif item["explicit_rider_confirmation"] is not False:
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "pending/declined confirmation must not be explicit")
        elif "selected_alternative_id" in item:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "selected_alternative_id requires a confirmed selection")
    alternative_by_id = {}
    for item in alternatives:
        aid = item["alternative_id"]
        if aid in alternative_by_id:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"duplicate alternative_id {aid}")
        try:
            scheduled_day = date.fromisoformat(item["scheduled_date"])
        except ValueError:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"alternative {aid} has an invalid scheduled_date")
            raise AssertionError("unreachable")
        if _weekday_label(scheduled_day) != item["weekday"]:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"alternative {aid} weekday does not match scheduled_date")
        plan_start = date.fromisoformat(result["plan_start_date"])
        elapsed = (scheduled_day - plan_start).days
        if elapsed < 0 or item["week"] != (elapsed // 7) + 1:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"alternative {aid} week does not match scheduled_date relative to plan_start_date")
        alternative_by_id[aid] = item
    slot_ids: set[str] = set()
    slot_alternative_ids: set[str] = set()
    for item in slots:
        if item["slot_id"] in slot_ids:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"duplicate slot_id {item['slot_id']}")
        slot_ids.add(item["slot_id"])
        slot_alternative_ids.add(item["alternative_id"])
        if item["alternative_id"] not in alternative_by_id and result["status"] != STATUS_READY:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"planned slot references unknown alternative {item['alternative_id']}")
    for conflict in conflicts:
        if conflict["requires_explicit_rider_confirmation"] or conflict["requires_alternative_selection"]:
            if conflict["conflict_id"] not in confirmation_by_conflict:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"conflict {conflict['conflict_id']} is missing confirmation state")
        if conflict["blocks_scheduling"] and result["status"] != STATUS_BLOCKED:
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "blocking conflict requires blocked status")
        if conflict.get("planned_session_key") is not None:
            if not (result["status"] == STATUS_BLOCKED and conflict["blocks_scheduling"]):
                if conflict["planned_session_key"] not in {alt["session_key"] for alt in alternatives}:
                    _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "conflict planned_session_key does not reference a session with alternatives")
        if conflict.get("alternative_id") is not None:
            alternative = alternative_by_id.get(conflict["alternative_id"])
            if alternative is None:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"conflict references unknown alternative {conflict['alternative_id']}")
            if conflict.get("planned_session_key") != alternative["session_key"]:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "conflict planned_session_key does not match referenced alternative")
            if conflict.get("date") != alternative["scheduled_date"] or conflict.get("weekday") != alternative["weekday"]:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "conflict date/weekday does not match referenced alternative")
            if conflict.get("week") is not None and conflict["week"] != alternative["week"]:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "conflict week does not match referenced alternative")
        if conflict.get("date") is not None and conflict.get("weekday") is not None:
            try:
                conflict_day = date.fromisoformat(conflict["date"])
            except ValueError:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "conflict date is invalid")
                raise AssertionError("unreachable")
            if _weekday_label(conflict_day) != conflict["weekday"]:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "conflict weekday does not match conflict date")

    if result["status"] == STATUS_BLOCKED:
        if not any(item["blocks_scheduling"] for item in conflicts):
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "blocked result requires at least one blocking conflict")
        if slots:
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "blocked result must have empty planned_slots")
        has_engine_gate = any(
            item["kind"] == KIND_ENGINE_GATE and item["blocks_scheduling"] for item in conflicts
        )
        if (confirmations or alternatives) and not has_engine_gate:
            _fail(
                "SCHEDULING_RESULT_STATUS_INCONSISTENT",
                "blocked result may expose placement context only for the engine gate",
            )
        if confirmations or alternatives:
            if any(
                item["blocks_scheduling"] and item["kind"] != KIND_ENGINE_GATE for item in conflicts
            ):
                _fail(
                    "SCHEDULING_RESULT_STATUS_INCONSISTENT",
                    "blocked result with placement context cannot contain other blocking conflicts",
                )
            if any(
                item["status"] != "confirmed"
                or item["explicit_rider_confirmation"] is not True
                or "confirmed_at" not in item
                for item in confirmations
            ):
                _fail(
                    "SCHEDULING_RESULT_STATUS_INCONSISTENT",
                    "blocked engine-gate placement context requires fully confirmed rider confirmations",
                )
    elif result["status"] == STATUS_CONFIRMATION_REQUIRED:
        if any(item["blocks_scheduling"] for item in conflicts):
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "confirmation_required must not contain blocking conflicts")
        if not any(item["requires_explicit_rider_confirmation"] or item["requires_alternative_selection"] for item in conflicts):
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "confirmation_required requires an explicit rider decision conflict")
        if not any(item["status"] != "confirmed" for item in confirmations):
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "confirmation_required requires unresolved confirmation")
        if not alternatives or slots:
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "confirmation_required requires alternatives and empty planned_slots")
    elif result["status"] == STATUS_READY:
        if result["synthetic"] or result["test_only"]:
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "synthetic/test-only result cannot be ready_for_engine")
        if result["rule_set_reference"]["approval_status"] != APPROVAL_APPROVED:
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "ready_for_engine requires approved rule set")
        if any(item["blocks_scheduling"] for item in conflicts):
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "ready_for_engine cannot contain blocking conflicts")
        if any(item["status"] != "confirmed" for item in confirmations):
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "ready_for_engine requires all confirmations confirmed")
        for item in confirmations:
            if item["explicit_rider_confirmation"] is not True or "confirmed_at" not in item:
                _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "ready_for_engine confirmations require explicit timestamped confirmation")
        if not slots:
            _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "ready_for_engine requires planned_slots")
        for slot in slots:
            source = slot["duration_source"]
            if source["approval_status"] != APPROVAL_APPROVED or source["duration_rule_status"] != "confirmed":
                _fail("SCHEDULING_RESULT_STATUS_INCONSISTENT", "ready_for_engine slots require approved confirmed durations")
            ref = result["rule_set_reference"]
            if (source["rule_set_id"], source["rule_set_version"], source["content_hash"]) != (
                ref["rule_set_id"], ref["rule_set_version"], ref["content_hash"]
            ):
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "slot duration provenance does not match rule_set_reference")
        selected_ids = {
            item["selected_alternative_id"] for item in confirmations
            if item["status"] == "confirmed" and "selected_alternative_id" in item
        }
        if selected_ids and not selected_ids <= slot_alternative_ids:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "selected alternatives are not represented in planned_slots")
    else:
        _fail("SCHEDULING_RESULT_SCHEMA_INVALID", "unknown scheduling result status")

    if planning_request is not None:
        for field, expected in (
            ("request_id", planning_request.get("request_id")),
            ("rider_id", planning_request.get("rider_id")),
            ("source_submission_id", planning_request.get("source_submission_id")),
            ("plan_start_date", planning_request.get("plan_start_date")),
        ):
            if result[field] != expected:
                _fail("SCHEDULING_RESULT_REFERENCE_INVALID", f"result {field} does not match planning request")
        targets = (planning_request.get("soft_preferences") or {}).get("weekday_targets", {})
        for alternative in alternatives:
            if targets.get(alternative["weekday"], 0) <= 0:
                _fail(
                    "SCHEDULING_RESULT_REFERENCE_INVALID",
                    "alternative weekday has 0 available minutes (unavailable) in the planning request",
                )
    if rule_set is not None:
        ref = result["rule_set_reference"]
        if (ref["rule_set_id"], ref["rule_set_version"], ref["content_hash"]) != (
            rule_set.get("rule_set_id"), rule_set.get("version"), rule_set.get("content_hash")
        ):
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "result rule_set_reference does not match rule set")
    if planning_request is not None and preserved_submission is not None and rule_set is not None and rider_decisions is not None:
        decisions = _normalize_rider_decisions(rider_decisions)
        expected_hash = canonical_hash({
            "planning_request": planning_request,
            "preserved_submission": _strip_notes(preserved_submission),
            "rule_set_reference": _rule_reference(rule_set),
            "rider_decisions": decisions,
        })
        if result["input_hash"] != expected_hash:
            _fail("SCHEDULING_RESULT_REFERENCE_INVALID", "result input_hash does not match canonical inputs")
    return deepcopy(result)

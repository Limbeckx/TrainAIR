"""Application adapter from confirmed onboarding submissions to the engine facade.

This module intentionally lives outside ``trainair_engine``. It validates the
onboarding submission against its checked-in contract, computes effective
rider-confirmed values without mutating the original submission, maps only
supported fields into a schema-valid ``engine-input`` envelope, and invokes the
public ``ValidatedEngine`` facade. It contains no prescription or training-rule
logic.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
import math
from pathlib import Path
from typing import Any

from trainair_actionability import ActionabilityAssessment, assess_actionability
from trainair_contracts import ValidatedEngine, make_contract_validators
from trainair_engine import deterministic_id
from trainair_rules import load_rule_set

CONTROL_FIELDS = frozenset({"removed_fields", "adult_confirmed"})
PROFILE_FIELDS = ("display_name", "email")
AVAILABILITY_FIELDS = (
    "availability_minutes",
    "long_ride_day",
    "max_sessions_per_week",
    "preference",
    "availability_notes",
)
FTP_GROUP = ("ftp_watts", "ftp_source", "ftp_method", "ftp_date")
EVENT_FIELDS = (
    "event_date",
    "event_distance_kilometers",
    "event_elevation_meters",
    "event_ambition",
)
KNOWN_DATA_FIELDS = frozenset({
    "goal_type",
    "duration_weeks",
    *EVENT_FIELDS,
    "rides_per_week",
    "longest_ride_kilometers",
    "structured_experience",
    "sensors",
    "indoor_setup",
    *FTP_GROUP,
    "heart_rate_bpm",
    "weight_kilograms",
    "terrain",
})
REMOVED_DATA_FIELDS = frozenset({"weekly_hours", "recent_break", "other_training"})
ADAPTER_SOURCE = "trainair_onboarding"


def diagnostic(
    code: str,
    message: str,
    *,
    status: str = "proposed",
    source: str = ADAPTER_SOURCE,
    fields: list[str] | None = None,
) -> dict[str, Any]:
    """Return a plain mapping diagnostic kept outside engine-contract objects."""
    item: dict[str, Any] = {"code": code, "message": message, "status": status, "source": source}
    if fields is not None:
        item["fields"] = list(fields)
    return item


class OnboardingMappingError(ValueError):
    """Raised when a submission cannot be mapped without silent repair."""

    def __init__(self, diagnostics: list[dict[str, Any]]):
        self.diagnostics = sorted(diagnostics, key=lambda item: (item["code"], item["message"]))
        details = "; ".join(f"{item['code']}: {item['message']}" for item in self.diagnostics)
        super().__init__(details)


@dataclass(frozen=True)
class OnboardingMapping:
    """Validated engine input plus separate mapping diagnostics and preserved input."""

    engine_input: dict[str, Any]
    mapping_diagnostics: list[dict[str, Any]]
    unmapped_fields: list[str]
    preserved_submission: dict[str, Any]


@dataclass(frozen=True)
class OnboardingEngineResult:
    """Raw result of the explicitly test-only synthetic mechanics proof.

    Application callers must use :func:`run_onboarding_engine`, which applies
    the actionability safeguard and never returns generated test-only output.
    """

    mapping: OnboardingMapping
    engine_output: dict[str, Any]

    @property
    def engine_input(self) -> dict[str, Any]:
        return self.mapping.engine_input

    @property
    def mapping_diagnostics(self) -> list[dict[str, Any]]:
        return self.mapping.mapping_diagnostics

    @property
    def unmapped_fields(self) -> list[str]:
        return self.mapping.unmapped_fields

    @property
    def preserved_submission(self) -> dict[str, Any]:
        return self.mapping.preserved_submission


@dataclass(frozen=True)
class ActionableOnboardingResult:
    """Safeguarded result; generated output is exposed only when actionable."""

    mapping: OnboardingMapping
    engine_output: dict[str, Any] | None
    actionability: ActionabilityAssessment

    @property
    def actionable(self) -> bool:
        return self.actionability.actionable

    @property
    def actionability_status(self) -> str:
        return "actionable" if self.actionable else "blocked"

    @property
    def actionable_output(self) -> dict[str, Any] | None:
        return self.engine_output if self.actionable else None

    @property
    def engine_input(self) -> dict[str, Any]:
        return self.mapping.engine_input

    @property
    def mapping_diagnostics(self) -> list[dict[str, Any]]:
        return self.mapping.mapping_diagnostics

    @property
    def unmapped_fields(self) -> list[str]:
        return self.mapping.unmapped_fields

    @property
    def preserved_submission(self) -> dict[str, Any]:
        return self.mapping.preserved_submission


class TestOnlyMechanicsError(ValueError):
    """Raised when the test-only mechanics proof is asked to use non-test fixtures."""

    __test__ = False


def _fail(*diagnostics: dict[str, str]) -> OnboardingMappingError:
    return OnboardingMappingError(list(diagnostics))


def _schema_messages(validator: Any, value: Any) -> list[str]:
    errors = sorted(
        validator.iter_errors(value),
        key=lambda error: (list(error.absolute_path), error.message),
    )
    return [f"{list(error.absolute_path)}: {error.message}" for error in errors]


def _validated_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _validate_submission(
    submission: Any,
    validators: dict[str, Any],
    rule_set: dict[str, Any],
) -> None:
    failures: list[dict[str, Any]] = []
    schema_messages = _schema_messages(validators["onboarding-submission"], submission)
    if schema_messages:
        failures.append(diagnostic(
            "ONBOARDING_SCHEMA_INVALID",
            f"submission failed onboarding-submission.schema.json validation: {'; '.join(schema_messages)}",
            source="onboarding-submission.schema.json",
        ))

    if not isinstance(submission, dict):
        if failures:
            raise OnboardingMappingError(failures)
        raise _fail(diagnostic(
            "SUBMISSION_NOT_OBJECT",
            "onboarding submission must be a JSON object",
            source="onboarding-submission.schema.json",
        ))

    if submission.get("submission_status") != "confirmed":
        failures.append(diagnostic(
            "SUBMISSION_NOT_CONFIRMED",
            "submission_status must be confirmed; draft or submitted onboarding is not actionable",
            source="US-004",
        ))

    if "confirmed_at" not in submission:
        failures.append(diagnostic(
            "MISSING_CONFIRMED_AT",
            "confirmed_at is required for an actionable confirmed submission",
            source="onboarding-submission.schema.json",
        ))
    elif not _validated_timestamp(submission.get("confirmed_at")):
        failures.append(diagnostic(
            "INVALID_CONFIRMED_AT",
            "confirmed_at must be a valid UTC ISO 8601 timestamp ending in Z",
            source="onboarding-submission.schema.json",
        ))

    corrections = submission.get("rider_corrections")
    if not isinstance(corrections, dict) or corrections.get("adult_confirmed") is not True:
        failures.append(diagnostic(
            "ADULT_CONFIRMATION_REQUIRED",
            "rider_corrections.adult_confirmed must be true; adult confirmation is not clinical clearance",
            source="US-011",
        ))

    if (
        rule_set.get("ownership_type") == "rider"
        and rule_set.get("rider_id") != submission.get("rider_id")
    ):
        failures.append(diagnostic(
            "RIDER_ID_MISMATCH",
            "submission rider_id does not match the rider-owned rule set rider_id",
            source="NFR-MOD-01",
        ))

    if failures:
        raise OnboardingMappingError(failures)


def _effective_values(submission: dict[str, Any]) -> dict[str, Any]:
    imported = submission.get("imported_values")
    corrections = submission.get("rider_corrections")
    if not isinstance(imported, dict):
        raise _fail(diagnostic(
            "IMPORTED_VALUES_REQUIRED",
            "imported_values must be a JSON object",
            source="onboarding-submission.schema.json",
        ))
    if not isinstance(corrections, dict):
        raise _fail(diagnostic(
            "RIDER_CORRECTIONS_REQUIRED",
            "rider_corrections must be a JSON object",
            source="onboarding-submission.schema.json",
        ))

    removed_raw = corrections.get("removed_fields", [])
    if not isinstance(removed_raw, list) or any(
        not isinstance(field, str) or not field for field in removed_raw
    ):
        raise _fail(diagnostic(
            "INVALID_REMOVED_FIELDS",
            "rider_corrections.removed_fields must be an array of non-empty field names",
            source="onboarding-submission.schema.json",
        ))
    removed = set(removed_raw)
    if removed & CONTROL_FIELDS:
        raise _fail(diagnostic(
            "REMOVED_CONTROL_FIELD",
            "removed_fields cannot contain control keys: "
            + ", ".join(sorted(removed & CONTROL_FIELDS)),
            source="US-004",
        ))

    corrected_fields = {field for field in corrections if field not in CONTROL_FIELDS}
    conflicts = sorted(removed & corrected_fields)
    if conflicts:
        raise _fail(diagnostic(
            "REMOVED_FIELD_ALSO_CORRECTED",
            "field cannot be both removed and corrected: " + ", ".join(conflicts),
            source="US-004",
        ))
    unknown_removals = sorted(field for field in removed if field not in imported)
    if unknown_removals:
        raise _fail(diagnostic(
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


def _decimal_number(value: Any, field: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail(diagnostic(
            "INVALID_MAPPED_NUMBER",
            f"{field} must be a finite number; no coercion was applied",
            source="engine-input.schema.json",
        ))
    try:
        number = Decimal(str(value))
    except InvalidOperation as error:
        raise _fail(diagnostic(
            "INVALID_MAPPED_NUMBER",
            f"{field} must be a finite number; no coercion was applied",
            source="engine-input.schema.json",
        )) from error
    if not number.is_finite():
        raise _fail(diagnostic(
            "INVALID_MAPPED_NUMBER",
            f"{field} must be a finite number; no coercion was applied",
            source="engine-input.schema.json",
        ))
    return number


def _require_finite_number(value: Any, field: str) -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise _fail(diagnostic(
            "INVALID_MAPPED_NUMBER",
            f"{field} must be a finite number; no coercion was applied",
            source="engine-input.schema.json",
        ))


def _json_number(number: Decimal) -> int | float:
    if number == number.to_integral_value():
        return int(number)
    return float(number)


def _kilometers_to_meters(value: Any, field: str, *, require_integer: bool = False) -> int | float:
    meters = _decimal_number(value, field) * Decimal(1000)
    if require_integer and meters != meters.to_integral_value():
        raise _fail(diagnostic(
            "NON_INTEGRAL_METER_VALUE",
            f"{field} converts to a non-integral number of meters; refusing to round",
            source="engine-input.schema.json",
        ))
    return _json_number(meters)


def _map_fields(
    submission: dict[str, Any],
    effective: dict[str, Any],
    rule_set: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    rider_id = submission["rider_id"]
    submission_id = submission["submission_id"]
    confirmed_at = submission["confirmed_at"]
    diagnostics: list[dict[str, Any]] = []
    unmapped: set[str] = set()

    for field in (
        "duration_weeks",
        "event_elevation_meters",
        "rides_per_week",
        "ftp_watts",
        "heart_rate_bpm",
        "weight_kilograms",
    ):
        if field in effective:
            _require_finite_number(effective[field], field)

    profile_seen: list[str] = []
    availability_seen: list[str] = []
    critical_power_seen: list[str] = []
    removed_seen: list[str] = []
    unknown_seen: list[str] = []
    for field in sorted(effective):
        if field in KNOWN_DATA_FIELDS:
            continue
        if field in REMOVED_DATA_FIELDS:
            removed_seen.append(field)
        elif field in PROFILE_FIELDS:
            profile_seen.append(field)
            unmapped.add(field)
        elif field in AVAILABILITY_FIELDS:
            availability_seen.append(field)
            unmapped.add(field)
        elif field.startswith("critical_power"):
            critical_power_seen.append(field)
            unmapped.add(field)
        else:
            unknown_seen.append(field)
            unmapped.add(field)

    if removed_seen:
        raise _fail(diagnostic(
            "REMOVED_ONBOARDING_FIELDS",
            "removed onboarding fields are not accepted and must be migrated/confirmed explicitly: "
            + ", ".join(removed_seen),
            status="blocked",
            source="engine-input.schema.json",
            fields=removed_seen,
        ))

    if profile_seen:
        diagnostics.append(diagnostic(
            "PROFILE_FIELDS_UNMAPPED",
            "profile fields are preserved in the onboarding submission and not mapped into engine-input: "
            + ", ".join(profile_seen),
            status="working-assumption",
            source="US-004",
            fields=profile_seen,
        ))
    if availability_seen:
        diagnostics.append(diagnostic(
            "AVAILABILITY_UNMAPPED",
            "weekly availability and scheduling preferences were omitted from engine-input because "
            "the recorded availability decisions do not yet have an approved weekly-to-dated "
            "scheduling implementation; fields: "
            + ", ".join(availability_seen),
            status="open",
            source="US-010",
            fields=availability_seen,
        ))
    if critical_power_seen:
        diagnostics.append(diagnostic(
            "CRITICAL_POWER_NOT_SUBSTITUTED",
            "critical-power fields are not FTP and were not mapped or substituted: "
            + ", ".join(critical_power_seen),
            status="proposed",
            source="US-015",
            fields=critical_power_seen,
        ))
    if unknown_seen:
        diagnostics.append(diagnostic(
            "UNMAPPED_ONBOARDING_FIELDS",
            "unsupported onboarding fields were preserved in the submission and not mapped: "
            + ", ".join(unknown_seen),
            status="open",
            source="engine-input.schema.json",
            fields=unknown_seen,
        ))
    diagnostics.append(diagnostic(
        "SAFETY_SCREENING_OPEN",
        "adult confirmation is not clinical clearance; no approved safety screening mapping exists, so "
        "safety_restrictions is omitted and remains open",
        status="open",
        source="US-011",
    ))

    if "goal_type" not in effective:
        raise _fail(diagnostic(
            "MISSING_GOAL_TYPE",
            "effective onboarding values must include goal_type",
            source="goal.schema.json",
        ))
    goal_type = effective["goal_type"]
    goal: dict[str, Any] = {
        "rider_id": rider_id,
        "goal_id": deterministic_id("goal", rider_id, submission_id),
        "goal_type": goal_type,
        # Working assumption: the confirmed onboarding timestamp is the goal creation time.
        "created_at": confirmed_at,
    }
    if goal_type == "event":
        if "duration_weeks" in effective:
            raise _fail(diagnostic(
                "EVENT_GOAL_HAS_DURATION",
                "event goal effective values must not contain duration_weeks",
                source="goal.schema.json",
            ))
        event: dict[str, Any] = {}
        if "event_date" in effective:
            event["event_date"] = effective["event_date"]
        if "event_distance_kilometers" in effective:
            event["distance_meters"] = _kilometers_to_meters(
                effective["event_distance_kilometers"],
                "event_distance_kilometers",
            )
        if "event_elevation_meters" in effective:
            event["elevation_meters"] = effective["event_elevation_meters"]
        if "event_ambition" in effective and effective["event_ambition"] != "":
            event["ambition"] = effective["event_ambition"]
        if event:
            goal["event"] = event
    else:
        present_event_fields = sorted(field for field in EVENT_FIELDS if field in effective)
        if present_event_fields:
            raise _fail(diagnostic(
                "NON_EVENT_GOAL_HAS_EVENT_FIELDS",
                "non-event goal effective values contain event fields: " + ", ".join(present_event_fields),
                source="goal.schema.json",
            ))
        if "duration_weeks" in effective:
            goal["duration_weeks"] = effective["duration_weeks"]

    if goal["rider_id"] != rider_id:
        raise _fail(diagnostic(
            "RIDER_ID_MISMATCH",
            "generated goal rider_id does not match submission rider_id",
            source="NFR-MOD-01",
        ))

    engine_input: dict[str, Any] = {
        "rider_id": rider_id,
        "engine_input_id": deterministic_id(
            "engine_input",
            rider_id,
            submission_id,
            rule_set["rule_set_id"],
            rule_set["content_hash"],
        ),
        "onboarding_reference": {"submission_id": submission_id},
        "goal": goal,
        "rule_set_reference": {
            "rule_set_id": rule_set["rule_set_id"],
            "version": rule_set["version"],
            "content_hash": rule_set["content_hash"],
        },
    }

    recent_keys = (
        "rides_per_week",
        "longest_ride_kilometers",
        "structured_experience",
    )
    if any(field in effective for field in recent_keys):
        recent: dict[str, Any] = {}
        for field in ("rides_per_week", "structured_experience"):
            if field in effective:
                recent[field] = effective[field]
        if "longest_ride_kilometers" in effective:
            recent["longest_ride_meters"] = _kilometers_to_meters(
                effective["longest_ride_kilometers"],
                "longest_ride_kilometers",
                require_integer=True,
            )
        engine_input["recent_riding"] = recent

    if "sensors" in effective or "indoor_setup" in effective:
        effort: dict[str, Any] = {}
        if "sensors" in effective:
            effort["sensors"] = effective["sensors"]
        if "indoor_setup" in effective:
            effort["indoor_setup"] = effective["indoor_setup"]
        engine_input["effort_capabilities"] = effort

    present_ftp_fields = [field for field in FTP_GROUP if field in effective]
    if present_ftp_fields and len(present_ftp_fields) != len(FTP_GROUP):
        raise _fail(diagnostic(
            "INCOMPLETE_FTP_PROVENANCE",
            "FTP watts, source, method, and date must remain together; present: "
            + ", ".join(present_ftp_fields),
            source="US-015",
        ))
    fitness: dict[str, Any] = {}
    for field in ("ftp_watts", "ftp_source", "ftp_method", "ftp_date", "heart_rate_bpm", "weight_kilograms", "terrain"):
        if field in effective:
            fitness[field] = effective[field]
    if fitness:
        engine_input["fitness_metrics"] = fitness

    return engine_input, diagnostics, sorted(unmapped)


def _build_mapping(
    submission: Any,
    rule_set: dict[str, Any],
    *,
    validators: dict[str, Any] | None = None,
) -> OnboardingMapping:
    available = validators if validators is not None else make_contract_validators()
    _validate_submission(submission, available, rule_set)
    assert isinstance(submission, dict)
    preserved = deepcopy(submission)
    effective = _effective_values(submission)
    engine_input, diagnostics, unmapped = _map_fields(submission, effective, rule_set)

    input_messages = _schema_messages(available["engine-input"], engine_input)
    if input_messages:
        raise _fail(diagnostic(
            "ENGINE_INPUT_SCHEMA_INVALID",
            f"mapped engine input failed engine-input.schema.json validation: {'; '.join(input_messages)}",
            source="engine-input.schema.json",
        ))

    return OnboardingMapping(
        engine_input=deepcopy(engine_input),
        mapping_diagnostics=sorted(diagnostics, key=lambda item: (item["code"], item["message"])),
        unmapped_fields=unmapped,
        preserved_submission=preserved,
    )


def effective_onboarding_values(submission: Any) -> dict[str, Any]:
    """Return a copy of the rider-confirmed effective submission values."""
    if not isinstance(submission, dict):
        raise _fail(diagnostic(
            "SUBMISSION_NOT_OBJECT",
            "onboarding submission must be a JSON object",
            source="onboarding-submission.schema.json",
        ))
    return deepcopy(_effective_values(submission))


def map_confirmed_onboarding_with_rule_set(
    submission: dict[str, Any],
    rule_set: dict[str, Any],
    *,
    validators: dict[str, Any] | None = None,
) -> OnboardingMapping:
    """Map a confirmed submission using an already-loaded verified rule set."""
    return _build_mapping(submission, rule_set, validators=validators)


def map_confirmed_onboarding(
    submission: dict[str, Any],
    rule_set_path: str | Path,
    *,
    validators: dict[str, Any] | None = None,
) -> OnboardingMapping:
    """Load a rule file, verify its hash/schema, and map a confirmed submission."""
    rule_set = load_rule_set(rule_set_path)
    return _build_mapping(submission, rule_set, validators=validators)


def run_onboarding_engine(
    submission: dict[str, Any],
    rule_set_path: str | Path,
    *,
    validators: dict[str, Any] | None = None,
) -> ActionableOnboardingResult:
    """Map a confirmed submission, invoke the public engine, and apply the safeguard.

    Generated output is exposed only when every required mapping/engine
    diagnostic is resolved and the result is neither synthetic nor test-only.
    Blocked engine output (which has no plan/session/workout identity) remains
    available for diagnostics; generated test-only or otherwise non-actionable
    output is withheld.
    """
    rule_set = load_rule_set(rule_set_path)
    mapping = _build_mapping(submission, rule_set, validators=validators)
    engine = ValidatedEngine(validators=validators) if validators is not None else ValidatedEngine()
    output = engine.generate_plan(mapping.engine_input, rule_set)
    prototype = rule_set.get("rules", {}).get("prototype", {})
    activation_status = prototype.get("activation") if isinstance(prototype, dict) else None
    assessment = assess_actionability(
        mapping.mapping_diagnostics,
        mapping.unmapped_fields,
        output,
        rule_validation_status=output.get("rule_set_validation_status"),
        production_activation_status=activation_status,
    )
    if output.get("status") != "generated":
        exposed_output: dict[str, Any] | None = output
    elif assessment.actionable:
        exposed_output = output
    else:
        exposed_output = None
    return ActionableOnboardingResult(
        mapping=mapping,
        engine_output=exposed_output,
        actionability=assessment,
    )


def run_synthetic_mechanics_proof(
    submission: dict[str, Any],
    rule_set_path: str | Path,
    *,
    validators: dict[str, Any] | None = None,
) -> OnboardingEngineResult:
    """Explicitly test-only synthetic mechanics proof; never actionable output.

    Refuses anything except an explicitly synthetic ``test_only_complete`` rule
    fixture, and requires the engine result to carry both synthetic/test-only
    markers. Use :func:`run_onboarding_engine` for application behavior.
    """
    rule_set = load_rule_set(rule_set_path)
    if rule_set.get("synthetic") is not True or rule_set.get("validation_status") != "test_only_complete":
        raise TestOnlyMechanicsError(
            "synthetic mechanics proof requires an explicitly synthetic test_only_complete rule file"
        )
    mapping = _build_mapping(submission, rule_set, validators=validators)
    engine = ValidatedEngine(validators=validators) if validators is not None else ValidatedEngine()
    output = engine.generate_plan(mapping.engine_input, rule_set)
    if output.get("synthetic") is not True or output.get("test_only") is not True:
        raise TestOnlyMechanicsError(
            "synthetic mechanics proof requires engine output marked synthetic and test_only"
        )
    return OnboardingEngineResult(mapping=mapping, engine_output=output)

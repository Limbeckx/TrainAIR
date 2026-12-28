"""Application service for saved single-rider plans, resume and version history.

This module is outside the pure deterministic engine. It validates incoming
application payloads against the checked-in contracts, loads the actual saved
onboarding submission from the local store, applies the synthetic scheduling
boundary, and records plan versions in the SQLite adapter. The current version
is mutable for rider decisions until superseded; earlier versions are retained
immutable/read-only. New record IDs and confirmation timestamps are assigned here in the application
layer; the pure engine stays deterministic and I/O-free.
"""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any, Callable
import uuid

from trainair_contracts import make_contract_validators
from trainair_engine.ports import PlanNotFound, SaveConflict, SubmissionNotFound
from trainair_rules import load_rule_set
from trainair_scheduling import SchedulingValidationError, run_synthetic_scheduling_mechanics
from trainair_storage import SQLiteSingleRiderStore, utc_now

ROOT = Path(__file__).resolve().parents[1]
RULE_SET_FIXTURE = ROOT / "docs" / "engine" / "rules" / "test-fixtures" / "raise-ftp-8w.complete.test-only.json"
SCHEDULE_BODY_KEYS = frozenset({
    "planning_request", "rider_decisions", "plan_id",
    "expected_revision", "expected_version", "change_reason",
})
DECISION_BODY_KEYS = frozenset({"rider_decisions", "expected_revision", "expected_version"})
INITIAL_CHANGE_REASON = "Initial plan"


class PlanValidationError(ValueError):
    """Application validation error carrying HTTP-friendly code/diagnostics."""

    __test__ = False

    def __init__(
        self,
        message: str,
        *,
        code: str = "validation_error",
        diagnostics: list[dict[str, Any]] | None = None,
        status_code: int = 422,
    ):
        super().__init__(message)
        self.code = code
        self.diagnostics = diagnostics or []
        self.status_code = status_code


def _notes_key(key: str) -> bool:
    lowered = key.lower()
    return lowered == "notes" or lowered.endswith("notes")


def strip_rider_notes(value: Any) -> Any:
    """Recursively remove rider-only notes fields from a JSON value."""
    if isinstance(value, dict):
        return {
            key: strip_rider_notes(item)
            for key, item in value.items()
            if not _notes_key(str(key))
        }
    if isinstance(value, list):
        return [strip_rider_notes(item) for item in value]
    return deepcopy(value)


def sanitize_onboarding_submission(submission: Any) -> Any:
    if not isinstance(submission, dict):
        return submission
    sanitized = strip_rider_notes(submission)
    corrections = sanitized.get("rider_corrections")
    if isinstance(corrections, dict) and isinstance(corrections.get("removed_fields"), list):
        corrections["removed_fields"] = [
            item for item in corrections["removed_fields"]
            if not (isinstance(item, str) and _notes_key(item))
        ]
        if not corrections["removed_fields"]:
            corrections.pop("removed_fields")
    return sanitized


def _schema_messages(validator: Any, value: Any) -> list[str]:
    errors = sorted(
        validator.iter_errors(value),
        key=lambda error: (list(error.absolute_path), error.message),
    )
    return [f"{list(error.absolute_path)}: {error.message}" for error in errors]


def _assessment_placeholders(rule_set: dict[str, Any]) -> list[dict[str, Any]]:
    prototype = rule_set["rules"]["prototype"]
    placeholders: list[dict[str, Any]] = []
    for item in prototype.get("assessments", []):
        if item.get("placeholder") is True and item.get("timing") in {"start", "week_8"}:
            placeholders.append({
                "timing": item["timing"],
                "week": 1 if item["timing"] == "start" else 8,
            })
    return placeholders


def _normalize_decisions(decisions: dict[str, Any]) -> dict[str, Any]:
    return {
        "confirmations": sorted(
            (deepcopy(item) for item in decisions["confirmations"]),
            key=lambda item: item["conflict_id"],
        )
    }


class SavedPlanService:
    """Single-rider local application use cases over the storage port."""

    def __init__(
        self,
        store: SQLiteSingleRiderStore,
        *,
        rule_set_path: str | Path = RULE_SET_FIXTURE,
        validators: dict[str, Any] | None = None,
        clock: Callable[[], str] | None = None,
        id_factory: Callable[[], str] | None = None,
    ) -> None:
        self.store = store
        self.rule_set_path = Path(rule_set_path)
        self.validators = validators if validators is not None else make_contract_validators()
        self._clock = clock or utc_now
        self._new_id = id_factory or (lambda: str(uuid.uuid4()))

    def now(self) -> str:
        return self._clock()

    def new_id(self) -> str:
        return self._new_id()

    def _load_rule_set(self) -> dict[str, Any]:
        return load_rule_set(self.rule_set_path)

    def _validate_contract(self, contract: str, value: Any, *, code: str, label: str) -> None:
        errors = _schema_messages(self.validators[contract], value)
        if errors:
            raise PlanValidationError(
                f"{label} failed contract validation",
                code=code,
                diagnostics=[{"code": code, "message": "; ".join(errors)}],
                status_code=422,
            )

    def _require_object(self, value: Any, label: str, *, code: str = "invalid_payload") -> dict[str, Any]:
        if not isinstance(value, dict):
            raise PlanValidationError(f"{label} must be a JSON object.", code=code)
        return value

    def _validate_envelope(self, payload: Any, allowed: frozenset[str]) -> dict[str, Any]:
        body = self._require_object(payload, "request body", code="invalid_request_shape")
        extra = set(body) - allowed
        if extra:
            raise PlanValidationError(
                f"Unsupported request fields: {sorted(extra)}",
                code="invalid_request_shape",
                diagnostics=[{"code": "invalid_request_shape", "fields": sorted(extra)}],
                status_code=400,
            )
        return body

    def _validate_submission_for_save(self, payload: dict[str, Any]) -> dict[str, Any]:
        if "onboarding_submission" in payload and isinstance(payload["onboarding_submission"], dict):
            payload = payload["onboarding_submission"]
        submission = sanitize_onboarding_submission(payload)
        if not isinstance(submission, dict):
            raise PlanValidationError("Confirmed onboarding submission must be a JSON object.", code="invalid_submission")
        if not isinstance(submission.get("rider_id"), str):
            raise PlanValidationError(
                "Confirmed onboarding submission requires rider_id.",
                code="ONBOARDING_SCHEMA_INVALID",
                diagnostics=[{"code": "ONBOARDING_SCHEMA_INVALID", "message": "rider_id is required"}],
            )
        if submission.get("submission_status") != "confirmed":
            raise PlanValidationError(
                "Only a confirmed onboarding submission can be saved.",
                code="SUBMISSION_NOT_CONFIRMED",
                diagnostics=[{"code": "SUBMISSION_NOT_CONFIRMED", "message": "submission_status must be confirmed"}],
            )
        corrections = submission.get("rider_corrections")
        if not isinstance(corrections, dict) or corrections.get("adult_confirmed") is not True:
            raise PlanValidationError(
                "Adult confirmation is required on a confirmed onboarding submission.",
                code="ADULT_CONFIRMATION_REQUIRED",
                diagnostics=[{"code": "ADULT_CONFIRMATION_REQUIRED", "message": "rider_corrections.adult_confirmed must be true"}],
            )
        if not isinstance(submission.get("imported_values"), dict):
            raise PlanValidationError(
                "Confirmed onboarding submission requires imported_values.",
                code="ONBOARDING_SCHEMA_INVALID",
                diagnostics=[{"code": "ONBOARDING_SCHEMA_INVALID", "message": "imported_values must be an object"}],
            )
        # Application layer assigns new record IDs and actual confirmation timestamps.
        submission["submission_id"] = self.new_id()
        submission["confirmed_at"] = self.now()
        errors = _schema_messages(self.validators["onboarding-submission"], submission)
        if errors:
            raise PlanValidationError(
                "Onboarding submission failed contract validation.",
                code="ONBOARDING_SCHEMA_INVALID",
                diagnostics=[{"code": "ONBOARDING_SCHEMA_INVALID", "message": "; ".join(errors)}],
            )
        return submission

    def save_onboarding_submission(self, payload: Any) -> dict[str, Any]:
        submission = self._validate_submission_for_save(self._require_object(payload, "onboarding submission"))
        saved = self.store.save_onboarding_submission(submission)
        return {
            "submission_id": saved["submission_id"],
            "rider_id": saved["rider_id"],
            "confirmed_at": saved["confirmed_at"],
            "submission_status": "confirmed",
        }

    def _load_submission_for_request(self, planning_request: dict[str, Any]) -> dict[str, Any]:
        source_submission_id = planning_request.get("source_submission_id")
        if not isinstance(source_submission_id, str) or not source_submission_id:
            raise PlanValidationError(
                "Planning request requires source_submission_id of a saved onboarding submission.",
                code="SOURCE_SUBMISSION_REQUIRED",
                diagnostics=[{"code": "SOURCE_SUBMISSION_REQUIRED", "message": "source_submission_id must be a saved submission ID"}],
            )
        submission = self.store.get_onboarding_submission(source_submission_id)
        if submission.get("submission_id") != source_submission_id:
            raise PlanValidationError(
                "Planning request source_submission_id does not match the saved onboarding submission.",
                code="SOURCE_SUBMISSION_MISMATCH",
                diagnostics=[{"code": "SOURCE_SUBMISSION_MISMATCH", "message": "submission ID mismatch"}],
            )
        if submission.get("rider_id") != planning_request.get("rider_id"):
            raise PlanValidationError(
                "Planning request rider_id does not match the saved onboarding submission.",
                code="SOURCE_SUBMISSION_MISMATCH",
                diagnostics=[{"code": "SOURCE_SUBMISSION_MISMATCH", "message": "rider ID mismatch"}],
            )
        return submission

    def _prepare_new_request(self, planning_request: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        request = strip_rider_notes(self._require_object(planning_request, "planning_request"))
        schema_errors = _schema_messages(self.validators["planning-request"], request)
        if schema_errors:
            raise PlanValidationError(
                "Planning request failed contract validation.",
                code="PLANNING_REQUEST_SCHEMA_INVALID",
                diagnostics=[{
                    "code": "PLANNING_REQUEST_SCHEMA_INVALID",
                    "message": "; ".join(schema_errors),
                }],
            )
        submission = self._load_submission_for_request(request)
        # Application layer assigns a new request ID and actual reconfirmation timestamp.
        request["request_id"] = self.new_id()
        request["confirmed_at"] = self.now()
        return request, submission

    def _evaluate(
        self,
        planning_request: dict[str, Any],
        submission: dict[str, Any],
        decisions: Any,
        rule_set: dict[str, Any],
        *,
        rule_reference: dict[str, str] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        if not isinstance(decisions, dict):
            raise PlanValidationError(
                "rider_decisions must be an explicit object containing confirmations.",
                code="RIDER_DECISIONS_INVALID",
                diagnostics=[{"code": "RIDER_DECISIONS_INVALID", "message": "rider_decisions must be an object"}],
            )
        result = run_synthetic_scheduling_mechanics(
            planning_request,
            submission,
            rule_set,
            decisions,
            validators=self.validators,
        )
        if rule_reference is not None:
            actual = result.get("rule_set_reference", {})
            if (
                actual.get("rule_set_id"), actual.get("rule_set_version"), actual.get("content_hash")
            ) != (
                rule_reference.get("rule_set_id"), rule_reference.get("rule_set_version"), rule_reference.get("content_hash")
            ):
                raise PlanValidationError(
                    "Saved plan rule-set reference no longer matches the loaded rule fixture.",
                    code="RULE_SET_REFERENCE_MISMATCH",
                    diagnostics=[{"code": "RULE_SET_REFERENCE_MISMATCH", "message": "saved plan rule set mismatch"}],
                    status_code=409,
                )
        return result, _normalize_decisions(decisions)

    def _version_snapshot(
        self,
        *,
        version_id: str,
        plan_id: str,
        rider_id: str,
        version_number: int,
        created_at: str,
        change_reason: str,
        source: str,
        submission: dict[str, Any],
        planning_request: dict[str, Any],
        result: dict[str, Any],
        decisions: dict[str, Any],
        placeholders: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "contract_version": "0.1.0",
            "version_id": version_id,
            "plan_id": plan_id,
            "rider_id": rider_id,
            "version_number": version_number,
            "created_at": created_at,
            "change_reason": change_reason,
            "source": source,
            "onboarding_submission": deepcopy(submission),
            "planning_request": deepcopy(planning_request),
            "scheduling_result": deepcopy(result),
            "rider_decisions": deepcopy(decisions),
            "rule_set_reference": deepcopy(result["rule_set_reference"]),
            "assessment_placeholders": deepcopy(placeholders),
        }

    def _plan_summary(
        self,
        *,
        plan_id: str,
        rider_id: str,
        created_at: str,
        updated_at: str,
        version_number: int,
        version_id: str,
        status: str,
        revision: int,
        versions: list[dict[str, Any]],
        rule_set_reference: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "contract_version": "0.1.0",
            "plan_id": plan_id,
            "rider_id": rider_id,
            "created_at": created_at,
            "updated_at": updated_at,
            "current_version_number": version_number,
            "current_version_id": version_id,
            "status": status,
            "revision": revision,
            "rule_set_reference": deepcopy(rule_set_reference),
            "versions": deepcopy(versions),
        }

    def _response_payload(
        self,
        *,
        result: dict[str, Any],
        placeholders: list[dict[str, Any]],
        plan: dict[str, Any],
        version: dict[str, Any],
        rule_set: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "scheduling_result": deepcopy(result),
            "assessment_placeholders": deepcopy(placeholders),
            "plan": deepcopy(plan),
            "current_version": deepcopy(version),
            "plan_id": plan["plan_id"],
            "version_number": plan["current_version_number"],
            "version_id": plan["current_version_id"],
            "revision": plan["revision"],
            "fixture": {
                "synthetic": True,
                "test_only": True,
                "rule_set_id": rule_set["rule_set_id"],
                "rule_set_version": rule_set["version"],
            },
        }

    def schedule(self, payload: Any) -> dict[str, Any]:
        body = self._validate_envelope(self._require_object(payload, "request body"), SCHEDULE_BODY_KEYS)
        if "planning_request" not in body or "rider_decisions" not in body:
            raise PlanValidationError(
                "planning_request and rider_decisions are required.",
                code="missing_explicit_inputs",
                diagnostics=[{"code": "missing_explicit_inputs", "required": ["planning_request", "rider_decisions"]}],
                status_code=400,
            )
        planning_request = body["planning_request"]
        rider_decisions = body["rider_decisions"]
        rule_set = self._load_rule_set()
        placeholders = _assessment_placeholders(rule_set)
        plan_id = body.get("plan_id")
        if plan_id is None:
            if "change_reason" in body or "expected_revision" in body or "expected_version" in body:
                raise PlanValidationError(
                    "A new plan does not accept plan_id revision or change_reason fields.",
                    code="invalid_request_shape",
                    status_code=400,
                )
            return self._create_initial_plan(
                planning_request, rider_decisions, rule_set, placeholders
            )
        return self._create_plan_version(
            plan_id,
            planning_request,
            rider_decisions,
            rule_set,
            placeholders,
            change_reason=body.get("change_reason"),
            expected_revision=body.get("expected_revision"),
            expected_version=body.get("expected_version"),
        )

    def _create_initial_plan(
        self,
        planning_request: Any,
        rider_decisions: Any,
        rule_set: dict[str, Any],
        placeholders: list[dict[str, Any]],
    ) -> dict[str, Any]:
        request, submission = self._prepare_new_request(planning_request)
        result, decisions = self._evaluate(request, submission, rider_decisions, rule_set)
        plan_id = self.new_id()
        version_id = self.new_id()
        now = self.now()
        version = self._version_snapshot(
            version_id=version_id,
            plan_id=plan_id,
            rider_id=request["rider_id"],
            version_number=1,
            created_at=now,
            change_reason=INITIAL_CHANGE_REASON,
            source="initial",
            submission=submission,
            planning_request=request,
            result=result,
            decisions=decisions,
            placeholders=placeholders,
        )
        saved_plan = self._plan_summary(
            plan_id=plan_id,
            rider_id=request["rider_id"],
            created_at=now,
            updated_at=now,
            version_number=1,
            version_id=version_id,
            status=result["status"],
            revision=1,
            versions=[{
                "version_number": 1,
                "version_id": version_id,
                "created_at": now,
                "change_reason": INITIAL_CHANGE_REASON,
                "source": "initial",
            }],
            rule_set_reference=result["rule_set_reference"],
        )
        self._validate_contract("plan-version", version, code="PLAN_VERSION_CONTRACT_INVALID", label="plan version")
        self._validate_contract("saved-plan", saved_plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        stored_plan = self.store.create_saved_plan(
            saved_plan,
            version,
            submission=submission,
            planning_request=request,
            result=result,
            decisions=decisions,
        )
        stored_version = self.store.get_plan_version(plan_id, 1)
        self._validate_contract("saved-plan", stored_plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        return self._response_payload(
            result=result,
            placeholders=placeholders,
            plan=stored_plan,
            version=stored_version,
            rule_set=rule_set,
        )

    def _create_plan_version(
        self,
        plan_id: Any,
        planning_request: Any,
        rider_decisions: Any,
        rule_set: dict[str, Any],
        placeholders: list[dict[str, Any]],
        *,
        change_reason: Any,
        expected_revision: Any,
        expected_version: Any,
    ) -> dict[str, Any]:
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanValidationError("plan_id must be a non-empty string.", code="invalid_plan_id", status_code=400)
        plan = self.store.get_saved_plan(plan_id)
        current_version = self.store.get_plan_version(plan_id, plan["current_version_number"])
        if not isinstance(change_reason, str) or not change_reason.strip():
            raise PlanValidationError(
                "A change reason is required when adjusting a confirmed plan.",
                code="CHANGE_REASON_REQUIRED",
                diagnostics=[{"code": "CHANGE_REASON_REQUIRED", "message": "change_reason is required for a new version"}],
                status_code=422,
            )
        if len(change_reason) > 500:
            raise PlanValidationError(
                "change_reason must be 500 characters or fewer.",
                code="CHANGE_REASON_INVALID",
                status_code=422,
            )
        if expected_revision is None and expected_version is None:
            raise PlanValidationError(
                "expected_revision or expected_version is required when creating a new plan version.",
                code="MISSING_EXPECTED_REVISION",
                status_code=400,
            )
        if expected_revision is not None and (
            not isinstance(expected_revision, int) or isinstance(expected_revision, bool)
        ):
            raise PlanValidationError("expected_revision must be an integer.", code="INVALID_EXPECTED_REVISION", status_code=400)
        if expected_version is not None and (
            not isinstance(expected_version, int) or isinstance(expected_version, bool)
        ):
            raise PlanValidationError("expected_version must be an integer.", code="INVALID_EXPECTED_VERSION", status_code=400)
        if expected_revision is not None and plan["revision"] != expected_revision:
            raise SaveConflict("saved plan revision does not match expected revision")
        if expected_version is not None and plan["current_version_number"] != expected_version:
            raise SaveConflict("saved plan version does not match expected version")
        check_revision = expected_revision if expected_revision is not None else plan["revision"]
        request, submission = self._prepare_new_request(planning_request)
        if request["rider_id"] != plan["rider_id"]:
            raise PlanValidationError(
                "Adjusted plan rider_id must match the saved plan rider_id.",
                code="RIDER_ID_MISMATCH",
                diagnostics=[{"code": "RIDER_ID_MISMATCH", "message": "rider_id mismatch"}],
                status_code=422,
            )
        result, decisions = self._evaluate(
            request,
            submission,
            rider_decisions,
            rule_set,
            rule_reference=current_version["rule_set_reference"],
        )
        version_number = plan["current_version_number"] + 1
        version_id = self.new_id()
        now = self.now()
        version = self._version_snapshot(
            version_id=version_id,
            plan_id=plan_id,
            rider_id=plan["rider_id"],
            version_number=version_number,
            created_at=now,
            change_reason=change_reason,
            source="adjustment",
            submission=submission,
            planning_request=request,
            result=result,
            decisions=decisions,
            placeholders=placeholders,
        )
        versions = list(plan["versions"]) + [{
            "version_number": version_number,
            "version_id": version_id,
            "created_at": now,
            "change_reason": change_reason,
            "source": "adjustment",
        }]
        next_plan = self._plan_summary(
            plan_id=plan_id,
            rider_id=plan["rider_id"],
            created_at=plan["created_at"],
            updated_at=now,
            version_number=version_number,
            version_id=version_id,
            status=result["status"],
            revision=plan["revision"] + 1,
            versions=versions,
            rule_set_reference=result["rule_set_reference"],
        )
        self._validate_contract("plan-version", version, code="PLAN_VERSION_CONTRACT_INVALID", label="plan version")
        self._validate_contract("saved-plan", next_plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        stored_plan = self.store.create_plan_version(
            plan_id,
            expected_revision=check_revision,
            expected_version_number=plan["current_version_number"],
            plan=next_plan,
            version=version,
            submission=submission,
            planning_request=request,
            result=result,
            decisions=decisions,
        )
        stored_version = self.store.get_plan_version(plan_id, version_number)
        return self._response_payload(
            result=result,
            placeholders=placeholders,
            plan=stored_plan,
            version=stored_version,
            rule_set=rule_set,
        )

    def save_rider_decisions(self, plan_id: str, payload: Any) -> dict[str, Any]:
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanValidationError("plan_id must be a non-empty string.", code="invalid_plan_id", status_code=400)
        body = self._validate_envelope(self._require_object(payload, "request body"), DECISION_BODY_KEYS)
        if "rider_decisions" not in body:
            raise PlanValidationError(
                "rider_decisions is required.",
                code="missing_rider_decisions",
                diagnostics=[{"code": "missing_rider_decisions", "message": "rider_decisions is required"}],
                status_code=400,
            )
        expected_revision = body.get("expected_revision")
        if expected_revision is None:
            raise PlanValidationError(
                "expected_revision is required to prevent lost updates.",
                code="MISSING_EXPECTED_REVISION",
                status_code=400,
            )
        if not isinstance(expected_revision, int) or isinstance(expected_revision, bool):
            raise PlanValidationError("expected_revision must be an integer.", code="INVALID_EXPECTED_REVISION", status_code=400)
        if "expected_version" in body:
            raise PlanValidationError(
                "Use expected_revision for saving rider decisions.",
                code="invalid_request_shape",
                status_code=400,
            )
        plan = self.store.get_saved_plan(plan_id)
        if plan["revision"] != expected_revision:
            raise SaveConflict("saved plan revision does not match expected revision")
        current_version = self.store.get_plan_version(plan_id, plan["current_version_number"])
        planning_request = current_version["planning_request"]
        submission = self.store.get_onboarding_submission(planning_request["source_submission_id"])
        if (
            submission.get("submission_id") != planning_request.get("source_submission_id")
            or submission.get("rider_id") != planning_request.get("rider_id")
        ):
            raise PlanValidationError(
                "Saved submission does not match the current planning request.",
                code="SOURCE_SUBMISSION_MISMATCH",
                status_code=422,
            )
        rule_set = self._load_rule_set()
        placeholders = current_version.get("assessment_placeholders") or _assessment_placeholders(rule_set)
        result, decisions = self._evaluate(
            deepcopy(planning_request),
            submission,
            body["rider_decisions"],
            rule_set,
            rule_reference=current_version["rule_set_reference"],
        )
        updated_version = deepcopy(current_version)
        updated_version["scheduling_result"] = deepcopy(result)
        updated_version["rider_decisions"] = deepcopy(decisions)
        updated_version["assessment_placeholders"] = deepcopy(placeholders)
        updated_version["rule_set_reference"] = deepcopy(result["rule_set_reference"])
        self._validate_contract(
            "plan-version", updated_version, code="PLAN_VERSION_CONTRACT_INVALID", label="plan version"
        )
        stored_plan = self.store.update_saved_plan_decisions(
            plan_id,
            expected_revision,
            version=updated_version,
            result=result,
            decisions=decisions,
        )
        stored_version = self.store.get_plan_version(plan_id, stored_plan["current_version_number"])
        return self._response_payload(
            result=result,
            placeholders=placeholders,
            plan=stored_plan,
            version=stored_version,
            rule_set=rule_set,
        )

    def list_saved_plans(self) -> dict[str, Any]:
        plans = self.store.list_saved_plans()
        for plan in plans:
            self._validate_contract("saved-plan", plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        return {"plans": plans}

    def get_saved_plan(self, plan_id: str) -> dict[str, Any]:
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanValidationError("plan_id must be a non-empty string.", code="invalid_plan_id", status_code=400)
        plan = self.store.get_saved_plan(plan_id)
        current_version = self.store.get_plan_version(plan_id, plan["current_version_number"])
        self._validate_contract("saved-plan", plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        self._validate_contract(
            "plan-version", current_version, code="PLAN_VERSION_CONTRACT_INVALID", label="plan version"
        )
        return {"plan": plan, "current_version": current_version}

    def get_plan_version(self, plan_id: str, version_number: int) -> dict[str, Any]:
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanValidationError("plan_id must be a non-empty string.", code="invalid_plan_id", status_code=400)
        plan = self.store.get_saved_plan(plan_id)
        version = self.store.get_plan_version(plan_id, version_number)
        self._validate_contract("saved-plan", plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        self._validate_contract("plan-version", version, code="PLAN_VERSION_CONTRACT_INVALID", label="plan version")
        return {
            "plan": plan,
            "version": version,
            "read_only": version_number != plan["current_version_number"],
        }


def format_api_error(error: Exception) -> tuple[int, dict[str, Any]]:
    """Map application exceptions to stable API error responses."""
    if isinstance(error, PlanValidationError):
        payload: dict[str, Any] = {"error": error.code, "message": str(error)}
        if error.diagnostics:
            payload["diagnostics"] = error.diagnostics
        return error.status_code, payload
    if isinstance(error, SchedulingValidationError):
        return 422, {
            "error": "validation_error",
            "diagnostics": error.diagnostics,
        }
    if isinstance(error, SubmissionNotFound):
        return 404, {"error": "submission_not_found", "message": "Saved onboarding submission was not found."}
    if isinstance(error, PlanNotFound):
        return 404, {"error": "plan_not_found", "message": "Saved plan or plan version was not found."}
    if isinstance(error, SaveConflict):
        return 409, {"error": "conflict", "message": str(error)}
    if isinstance(error, Exception):
        return 500, {"error": "internal_error", "message": "The local API could not complete the request."}
    return 500, {"error": "internal_error"}


def parse_version_number(value: str) -> int | None:
    if not value.isdigit() or int(value) < 1:
        return None
    return int(value)

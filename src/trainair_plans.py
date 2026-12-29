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
import re
from typing import Any, Callable
import uuid

from trainair_contracts import make_contract_validators
from trainair_engine.ports import PlanNotFound, SaveConflict, SubmissionNotFound
from trainair_engine.rules import RuleSetError
from trainair_generation import GenerationError, generate_draft_from_saved_plan
from trainair_karoo_export import (
    KarooExportError,
    KarooMCPAdapter,
    KarooOutcomeUnknown,
    build_karoo_export_review,
)
from trainair_rules import load_bundled_rule_set, load_rule_set
from trainair_scheduling import (
    SchedulingValidationError,
    SyntheticSchedulingError,
    run_synthetic_scheduling_mechanics,
)
from trainair_storage import SQLiteSingleRiderStore, utc_now

RULE_SET_FIXTURE_RESOURCE = "rules/test-fixtures/raise-ftp-8w.complete.test-only.json"
SCHEDULE_BODY_KEYS = frozenset({
    "planning_request", "rider_decisions", "plan_id",
    "expected_revision", "expected_version", "change_reason",
})
DECISION_BODY_KEYS = frozenset({"rider_decisions", "expected_revision", "expected_version"})
SESSION_FEEDBACK_BODY_KEYS = frozenset({
    "session_identity", "status", "rpe", "clear_rpe", "expected_revision",
})
GENERATE_BODY_KEYS = frozenset({"expected_revision"})
KAROO_EXPORT_BODY_KEYS = frozenset({"expected_revision", "source_hash", "confirm"})
KAROO_RETRY_BODY_KEYS = frozenset({"expected_revision", "source_hash", "confirm", "failed_export_id"})
FEEDBACK_STATUSES = frozenset({"scheduled", "completed", "skipped", "missed"})
INITIAL_CHANGE_REASON = "Initial plan"
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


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


def _session_identity_key(identity: dict[str, Any]) -> str:
    session_key = identity.get("session_key", "")
    if identity.get("alternative_id") is not None:
        return f"{session_key}|alternative:{identity['alternative_id']}"
    if identity.get("slot_id") is not None:
        return f"{session_key}|slot:{identity['slot_id']}"
    raise ValueError("session identity requires alternative_id or slot_id")


def _confirmed_placements(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Return confirmed calendar placements from a scheduling result.

    A multi-option session is confirmed only after the rider has confirmed the
    selected alternative and any required outside-target confirmation. A
    single-option session with no required confirmation is deterministically
    placed and already confirmed. Slots (when an approved result provides them)
    use slot_id; runtime alternatives use alternative_id.
    """
    slots = result.get("planned_slots") or []
    if slots:
        conflicts = result.get("conflicts") or []
        confirmations = {
            item["conflict_id"]: item for item in (result.get("confirmations") or [])
        }
        if result.get("status") != "ready_for_engine":
            return []
        confirmed_slots: list[dict[str, Any]] = []
        for slot in slots:
            eligible = True
            for conflict in conflicts:
                conflict_id = conflict.get("conflict_id")
                confirmation = confirmations.get(conflict_id) or {}
                confirmed = (
                    confirmation.get("status") == "confirmed"
                    and confirmation.get("explicit_rider_confirmation") is True
                )
                if (
                    conflict.get("requires_alternative_selection")
                    and conflict.get("planned_session_key") == slot.get("session_key")
                ):
                    if not confirmed or confirmation.get("selected_alternative_id") != slot.get("alternative_id"):
                        eligible = False
                        break
                elif (
                    conflict.get("requires_explicit_rider_confirmation")
                    and not conflict.get("requires_alternative_selection")
                    and conflict.get("alternative_id") == slot.get("alternative_id")
                ):
                    if not confirmed:
                        eligible = False
                        break
            if eligible:
                confirmed_slots.append({
                    "session_key": slot["session_key"],
                    "slot_id": slot["slot_id"],
                })
        return confirmed_slots
    alternatives = result.get("placement_alternatives") or []
    by_session: dict[str, list[dict[str, Any]]] = {}
    for alternative in alternatives:
        by_session.setdefault(alternative["session_key"], []).append(alternative)
    conflicts = result.get("conflicts") or []
    confirmations = {
        item["conflict_id"]: item for item in (result.get("confirmations") or [])
    }
    placements: list[dict[str, Any]] = []
    for alternative in alternatives:
        session_key = alternative["session_key"]
        selection = next(
            (
                conflict for conflict in conflicts
                if conflict.get("requires_alternative_selection")
                and conflict.get("planned_session_key") == session_key
            ),
            None,
        )
        if selection is not None:
            confirmation = confirmations.get(selection["conflict_id"]) or {}
            if not (
                confirmation.get("status") == "confirmed"
                and confirmation.get("explicit_rider_confirmation") is True
                and confirmation.get("selected_alternative_id") == alternative["alternative_id"]
            ):
                continue
        elif len(by_session.get(session_key, [])) != 1:
            continue
        outside = next(
            (
                conflict for conflict in conflicts
                if conflict.get("alternative_id") == alternative["alternative_id"]
                and conflict.get("requires_explicit_rider_confirmation") is True
                and not conflict.get("requires_alternative_selection")
            ),
            None,
        )
        if outside is not None:
            confirmation = confirmations.get(outside["conflict_id"]) or {}
            if not (
                confirmation.get("status") == "confirmed"
                and confirmation.get("explicit_rider_confirmation") is True
            ):
                continue
        placements.append({
            "session_key": session_key,
            "alternative_id": alternative["alternative_id"],
        })
    return placements


class SavedPlanService:
    """Single-rider local application use cases over the storage port."""

    def __init__(
        self,
        store: SQLiteSingleRiderStore,
        *,
        rule_set_path: str | Path | None = None,
        validators: dict[str, Any] | None = None,
        clock: Callable[[], str] | None = None,
        id_factory: Callable[[], str] | None = None,
        karoo_adapter: Any | None = None,
    ) -> None:
        self.store = store
        self.rule_set_path = None if rule_set_path is None else Path(rule_set_path)
        self.validators = validators if validators is not None else make_contract_validators()
        self._clock = clock or utc_now
        self._new_id = id_factory or (lambda: str(uuid.uuid4()))
        self.karoo_adapter = karoo_adapter if karoo_adapter is not None else KarooMCPAdapter.from_env()

    def now(self) -> str:
        return self._clock()

    def new_id(self) -> str:
        return self._new_id()

    def _load_rule_set(self) -> dict[str, Any]:
        if self.rule_set_path is None:
            return load_bundled_rule_set(RULE_SET_FIXTURE_RESOURCE)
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

    def _normalize_session_identity(self, value: Any) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise PlanValidationError(
                "session_identity must be an object with session_key and exactly one of alternative_id or slot_id.",
                code="INVALID_SESSION_REFERENCE",
                status_code=422,
            )
        allowed = {"session_key", "alternative_id", "slot_id"}
        extra = set(value) - allowed
        session_key = value.get("session_key")
        alternative_id = value.get("alternative_id")
        slot_id = value.get("slot_id")
        if (
            extra
            or not isinstance(session_key, str)
            or not session_key.strip()
            or len(session_key) > 200
            or (alternative_id is None) == (slot_id is None)
        ):
            raise PlanValidationError(
                "session_identity must contain session_key and exactly one of alternative_id or slot_id.",
                code="INVALID_SESSION_REFERENCE",
                status_code=422,
            )
        chosen = alternative_id if alternative_id is not None else slot_id
        if not isinstance(chosen, str) or not UUID_RE.match(chosen):
            raise PlanValidationError(
                "session_identity alternative_id or slot_id must be a valid identifier.",
                code="INVALID_SESSION_REFERENCE",
                status_code=422,
            )
        identity: dict[str, Any] = {"session_key": session_key}
        if alternative_id is not None:
            identity["alternative_id"] = alternative_id
        else:
            identity["slot_id"] = slot_id
        return identity

    def _session_feedback_for_version(self, plan_id: str, version: dict[str, Any]) -> list[dict[str, Any]]:
        feedback = self.store.list_session_feedback(plan_id, version["version_id"])
        for item in feedback:
            self._validate_contract(
                "session-feedback",
                item,
                code="SESSION_FEEDBACK_CONTRACT_INVALID",
                label="session feedback",
            )
        return feedback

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
        identity_seed: str | None = None,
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
            identity_seed=identity_seed,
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

    def _identity_seed_for_version(
        self,
        plan_id: str,
        plan: dict[str, Any],
        version: dict[str, Any],
        rule_set: dict[str, Any],
    ) -> str:
        """Find the identity seed that reproduces a stored version's result IDs.

        Pre-existing plans were created with session/alternative IDs derived from
        that version's planning request_id. Newer versions inherit their seed
        from the version being superseded so a placement that survives keeps its
        identity. The legacy fixed-salt seed covers plans created by the brief
        unmerged branch before this compatibility fallback existed.
        """
        candidates: list[str] = ["stable-session"]
        for summary in plan.get("versions") or []:
            try:
                stored_version = self.store.get_plan_version(plan_id, summary["version_number"])
            except PlanNotFound:
                continue
            request_id = stored_version.get("planning_request", {}).get("request_id")
            if isinstance(request_id, str) and request_id and request_id not in candidates:
                candidates.append(request_id)
        current_request_id = version.get("planning_request", {}).get("request_id")
        if isinstance(current_request_id, str) and current_request_id and current_request_id not in candidates:
            candidates.append(current_request_id)
        stored_result = version.get("scheduling_result") or {}
        stored_decisions = version.get("rider_decisions") or {"confirmations": []}
        submission = version.get("onboarding_submission")
        planning_request = version.get("planning_request")
        if not isinstance(submission, dict) or not isinstance(planning_request, dict):
            return current_request_id or ""
        for candidate in candidates:
            try:
                result = run_synthetic_scheduling_mechanics(
                    deepcopy(planning_request),
                    deepcopy(submission),
                    rule_set,
                    deepcopy(stored_decisions),
                    validators=self.validators,
                    identity_seed=candidate,
                )
            except (SchedulingValidationError, SyntheticSchedulingError, RuleSetError):
                continue
            if result == stored_result:
                return candidate
        return current_request_id or ""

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

    def _latest_generation_for_version(
        self,
        plan: dict[str, Any],
        version: dict[str, Any],
    ) -> dict[str, Any] | None:
        generation = self.store.get_latest_plan_generation(plan["plan_id"], version["version_id"])
        if generation is None:
            return None
        projection = deepcopy(generation)
        projection["draft"] = True
        projection["stale"] = (
            generation["scheduling_input_hash"] != version["scheduling_result"]["input_hash"]
        )
        projection["read_only"] = version["version_id"] != plan["current_version_id"]
        return projection

    def _karoo_export_projection(
        self,
        record: dict[str, Any] | None,
        plan: dict[str, Any],
        version: dict[str, Any],
        *,
        matches_current_source: bool | None = None,
    ) -> dict[str, Any] | None:
        if record is None:
            return None
        projection = deepcopy(record)
        projection["read_only"] = version["version_id"] != plan["current_version_id"]
        projection["last_known_state"] = True
        projection["synchronized"] = False
        if matches_current_source is not None:
            projection["matches_current_source"] = matches_current_source
        return projection

    def _karoo_exports_for_version(
        self,
        plan: dict[str, Any],
        version: dict[str, Any],
    ) -> list[dict[str, Any]]:
        records = self.store.list_karoo_workout_exports(plan["plan_id"], version["version_id"])
        return [
            self._karoo_export_projection(record, plan, version)
            for record in records
        ]

    @staticmethod
    def _karoo_error_to_plan_error(error: KarooExportError) -> PlanValidationError:
        return PlanValidationError(
            str(error),
            code=error.code,
            diagnostics=error.diagnostics,
            status_code=error.status_code,
        )

    def _load_karoo_source(
        self,
        plan_id: str,
        version_number: int,
        workout_id: str,
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanValidationError("plan_id must be a non-empty string.", code="invalid_plan_id", status_code=400)
        if not isinstance(version_number, int) or isinstance(version_number, bool) or version_number < 1:
            raise PlanValidationError("version_number must be a positive integer.", code="invalid_version_number", status_code=400)
        if not isinstance(workout_id, str) or not workout_id.strip():
            raise PlanValidationError("workout_id must be a non-empty string.", code="WORKOUT_ID_INVALID", status_code=400)
        plan = self.store.get_saved_plan(plan_id)
        version = self.store.get_plan_version(plan_id, version_number)
        self._validate_contract("saved-plan", plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        self._validate_contract(
            "plan-version", version, code="PLAN_VERSION_CONTRACT_INVALID", label="plan version"
        )
        if version_number != plan["current_version_number"]:
            raise PlanValidationError(
                "Only the current plan version can be reviewed for Karoo export.",
                code="READ_ONLY_VERSION",
                status_code=409,
            )
        if version["plan_id"] != plan_id or version["rider_id"] != plan["rider_id"]:
            raise PlanValidationError(
                "Plan version does not match the saved plan/rider.",
                code="CROSS_RIDER_ACCESS",
                status_code=403,
            )
        generation = self.store.get_latest_plan_generation(plan_id, version["version_id"])
        if generation is None:
            raise PlanValidationError(
                "Generate a draft before reviewing a Karoo export.",
                code="GENERATION_REQUIRED",
                status_code=409,
            )
        if generation["scheduling_input_hash"] != version["scheduling_result"]["input_hash"]:
            raise PlanValidationError(
                "Draft generation is stale after scheduling decision changes; regenerate before exporting.",
                code="GENERATION_STALE",
                status_code=409,
            )
        confirmed_placements = _confirmed_placements(version["scheduling_result"])
        try:
            review = build_karoo_export_review(
                plan=plan,
                version=version,
                generation=generation,
                workout_id=workout_id,
                confirmed_placements=confirmed_placements,
            )
        except KarooExportError as error:
            raise self._karoo_error_to_plan_error(error) from error
        return plan, version, generation, review, confirmed_placements

    def karoo_auth_status(self) -> dict[str, Any]:
        adapter = self.karoo_adapter
        config_error = getattr(adapter, "configuration_error", None)
        if isinstance(config_error, KarooExportError):
            raise self._karoo_error_to_plan_error(config_error)
        if not bool(getattr(adapter, "is_configured", False)):
            return {"configured": False, "authorized": False, "expires_at": None}
        try:
            status = adapter.auth_status()
        except KarooExportError as error:
            raise self._karoo_error_to_plan_error(error) from error
        if not isinstance(status, dict) or not isinstance(status.get("authorized"), bool):
            raise PlanValidationError(
                "KarooMCP returned malformed authorization status.",
                code="KAROO_MALFORMED_RESPONSE",
                status_code=502,
            )
        return {
            "configured": True,
            "authorized": status["authorized"],
            "expires_at": status.get("expires_at"),
        }

    def karoo_authorization_url(self) -> dict[str, Any]:
        adapter = self.karoo_adapter
        config_error = getattr(adapter, "configuration_error", None)
        if isinstance(config_error, KarooExportError):
            raise self._karoo_error_to_plan_error(config_error)
        if not bool(getattr(adapter, "is_configured", False)):
            raise PlanValidationError(
                "KarooMCP URL and MCP bearer key are not configured in server-side environment variables.",
                code="KAROO_NOT_CONFIGURED",
                status_code=503,
            )
        try:
            result = adapter.authorization_url()
        except KarooExportError as error:
            raise self._karoo_error_to_plan_error(error) from error
        if not isinstance(result, dict) or not isinstance(result.get("authorization_url"), str):
            raise PlanValidationError(
                "KarooMCP returned malformed authorization URL data.",
                code="KAROO_MALFORMED_RESPONSE",
                status_code=502,
            )
        return {
            "configured": True,
            "authorization_url": result["authorization_url"],
            "redirect_uri": result.get("redirect_uri"),
        }

    def preview_karoo_export(self, plan_id: str, version_number: int, workout_id: str) -> dict[str, Any]:
        plan, version, generation, review, _confirmed = self._load_karoo_source(
            plan_id, version_number, workout_id
        )
        exact = self.store.get_karoo_workout_export_for_source(
            plan_id,
            version["version_id"],
            generation["generation_id"],
            review["session_key"],
            review["session_id"],
            workout_id,
            review["source_hash"],
        )
        records = self.store.list_karoo_workout_exports(plan_id, version["version_id"])
        last_known = exact
        matches = exact is not None
        if last_known is None:
            last_known = next((item for item in records if item["workout_id"] == workout_id), None)
        return {
            "preview": review,
            "last_known_export": self._karoo_export_projection(
                last_known, plan, version, matches_current_source=matches
            ),
        }

    def _parse_karoo_export_body(
        self,
        payload: Any,
        *,
        allowed_keys: frozenset[str],
        retry: bool = False,
    ) -> tuple[int, str, str | None]:
        body = self._validate_envelope(self._require_object(payload, "request body"), allowed_keys)
        expected_revision = body.get("expected_revision")
        if not isinstance(expected_revision, int) or isinstance(expected_revision, bool) or expected_revision < 0:
            raise PlanValidationError(
                "expected_revision must be an integer.",
                code="INVALID_EXPECTED_REVISION",
                status_code=400,
            )
        source_hash = body.get("source_hash")
        if not isinstance(source_hash, str) or not source_hash.strip() or len(source_hash) > 200:
            raise PlanValidationError(
                "source_hash must be the reviewed source hash returned by the export preview.",
                code="SOURCE_HASH_REQUIRED",
                status_code=400,
            )
        if body.get("confirm") is not True:
            raise PlanValidationError(
                "Explicit confirmation (confirm: true) is required before sending a workout to Karoo.",
                code="CONFIRMATION_REQUIRED",
                status_code=422,
                diagnostics=[{"code": "CONFIRMATION_REQUIRED", "message": "confirm must be true"}],
            )
        failed_export_id = None
        if retry:
            failed_export_id = body.get("failed_export_id")
            if failed_export_id is not None:
                if (
                    not isinstance(failed_export_id, str)
                    or not failed_export_id.strip()
                    or len(failed_export_id) > 200
                ):
                    raise PlanValidationError(
                        "failed_export_id must identify the latest failed export attempt.",
                        code="INVALID_FAILED_EXPORT_ID",
                        status_code=400,
                    )
        return expected_revision, source_hash, failed_export_id

    def _require_karoo_export_adapter(self) -> KarooMCPAdapter:
        adapter = self.karoo_adapter
        config_error = getattr(adapter, "configuration_error", None)
        if isinstance(config_error, KarooExportError):
            raise self._karoo_error_to_plan_error(config_error)
        if not bool(getattr(adapter, "is_configured", False)):
            raise PlanValidationError(
                "KarooMCP URL and MCP bearer key are not configured in server-side environment variables.",
                code="KAROO_NOT_CONFIGURED",
                status_code=503,
            )
        return adapter

    def _new_karoo_export_attempt(
        self,
        *,
        plan: dict[str, Any],
        version: dict[str, Any],
        generation: dict[str, Any],
        review: dict[str, Any],
        plan_id: str,
        workout_id: str,
        expected_revision: int,
        retry_of_export_id: str | None = None,
    ) -> dict[str, Any]:
        now = self.now()
        return {
            "export_id": self.new_id(),
            "plan_id": plan_id,
            "version_id": version["version_id"],
            "version_number": version["version_number"],
            "generation_id": generation["generation_id"],
            "rider_id": plan["rider_id"],
            "session_key": review["session_key"],
            "session_id": review["session_id"],
            "workout_id": workout_id,
            "source_hash": review["source_hash"],
            "reviewed_payload": deepcopy(review["karoo_workout"]),
            "planned_date": review["planned_date"],
            "provenance": deepcopy(review["provenance"]),
            "status": "sending",
            "confirmed_at": now,
            "confirmed_revision": expected_revision,
            "hammerhead_workout_id": None,
            "receipt": None,
            "error_code": None,
            "error_message": None,
            "created_at": now,
            "updated_at": now,
            "retry_of_export_id": retry_of_export_id,
        }

    def _send_karoo_export_attempt(
        self,
        *,
        plan_id: str,
        version_number: int,
        review: dict[str, Any],
        adapter: Any,
        export: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            outcome = adapter.create_workout(
                workout=deepcopy(review["karoo_workout"]),
                planned_date=review["planned_date"],
            )
            if (
                not isinstance(outcome, dict)
                or not isinstance(outcome.get("hammerhead_workout_id"), str)
                or not outcome["hammerhead_workout_id"].strip()
            ):
                raise KarooOutcomeUnknown(
                    "Outcome unknown. KarooMCP returned an ambiguous create result without a workout ID; "
                    "the workout may have been staged. Check Hammerhead on your Karoo before manual "
                    "reconciliation. No automatic retry was attempted.",
                    code="KAROO_AMBIGUOUS_RECEIPT",
                    status_code=502,
                    outcome_unknown=True,
                )
            receipt = outcome.get("receipt")
            receipt = deepcopy(receipt) if isinstance(receipt, dict) else {"id": outcome["hammerhead_workout_id"]}
            updated = self.store.update_karoo_workout_export(
                export["export_id"],
                status="staged",
                hammerhead_workout_id=outcome["hammerhead_workout_id"],
                receipt=receipt,
                error_code=None,
                error_message=None,
                updated_at=self.now(),
            )
        except KarooOutcomeUnknown as error:
            updated = self.store.update_karoo_workout_export(
                export["export_id"],
                status="unknown",
                error_code=error.code,
                error_message=str(error)[:300],
                updated_at=self.now(),
            )
        except KarooExportError as error:
            status = "unknown" if error.outcome_unknown else "failed"
            updated = self.store.update_karoo_workout_export(
                export["export_id"],
                status=status,
                error_code=error.code,
                error_message=str(error)[:300],
                updated_at=self.now(),
            )
        except Exception:  # noqa: BLE001 - never leak provider/transport internals; never retry
            updated = self.store.update_karoo_workout_export(
                export["export_id"],
                status="unknown",
                error_code="KAROO_OUTCOME_UNKNOWN",
                error_message=(
                    "Outcome unknown. KarooMCP did not return a confirmed result; the workout may have been staged. "
                    "Check Hammerhead on your Karoo before manual reconciliation. No automatic retry was attempted."
                ),
                updated_at=self.now(),
            )
        return self._karoo_export_response(
            plan_id, version_number, updated, idempotent_replay=False
        )

    def export_karoo_workout(
        self,
        plan_id: str,
        version_number: int,
        workout_id: str,
        payload: Any,
    ) -> dict[str, Any]:
        expected_revision, source_hash, _unused = self._parse_karoo_export_body(
            payload, allowed_keys=KAROO_EXPORT_BODY_KEYS
        )
        plan, version, generation, review, _confirmed = self._load_karoo_source(
            plan_id, version_number, workout_id
        )
        if source_hash != review["source_hash"]:
            raise PlanValidationError(
                "The reviewed workout source hash does not match the current generated draft; reload the preview before sending.",
                code="SOURCE_HASH_MISMATCH",
                status_code=409,
            )
        existing = self.store.get_karoo_workout_export_for_source(
            plan_id,
            version["version_id"],
            generation["generation_id"],
            review["session_key"],
            review["session_id"],
            workout_id,
            review["source_hash"],
        )
        if existing is not None:
            if expected_revision not in {plan["revision"], existing.get("confirmed_revision")}:
                raise SaveConflict("saved plan revision does not match expected revision")
            return self._karoo_export_response(
                plan_id, version_number, existing, idempotent_replay=True
            )
        if plan["revision"] != expected_revision:
            raise SaveConflict("saved plan revision does not match expected revision")
        adapter = self._require_karoo_export_adapter()
        export = self._new_karoo_export_attempt(
            plan=plan,
            version=version,
            generation=generation,
            review=review,
            plan_id=plan_id,
            workout_id=workout_id,
            expected_revision=expected_revision,
        )
        try:
            self.store.begin_karoo_workout_export(plan_id, expected_revision, export=export)
        except SaveConflict:
            existing = self.store.get_karoo_workout_export_for_source(
                plan_id,
                version["version_id"],
                generation["generation_id"],
                review["session_key"],
                review["session_id"],
                workout_id,
                review["source_hash"],
            )
            if existing is not None and expected_revision in {plan["revision"], existing.get("confirmed_revision")}:
                return self._karoo_export_response(
                    plan_id, version_number, existing, idempotent_replay=True
                )
            raise
        return self._send_karoo_export_attempt(
            plan_id=plan_id,
            version_number=version_number,
            review=review,
            adapter=adapter,
            export=export,
        )

    def retry_karoo_workout_export(
        self,
        plan_id: str,
        version_number: int,
        workout_id: str,
        payload: Any,
    ) -> dict[str, Any]:
        expected_revision, source_hash, failed_export_id = self._parse_karoo_export_body(
            payload, allowed_keys=KAROO_RETRY_BODY_KEYS, retry=True
        )
        plan, version, generation, review, _confirmed = self._load_karoo_source(
            plan_id, version_number, workout_id
        )
        if source_hash != review["source_hash"]:
            raise PlanValidationError(
                "The reviewed workout source hash does not match the current generated draft; reload the preview before retrying.",
                code="SOURCE_HASH_MISMATCH",
                status_code=409,
            )
        source_key = (
            plan_id,
            version["version_id"],
            generation["generation_id"],
            review["session_key"],
            review["session_id"],
            workout_id,
            review["source_hash"],
        )
        latest = self.store.get_karoo_workout_export_for_source(*source_key)
        if latest is None:
            raise PlanValidationError(
                "No export attempt exists for this reviewed workout; send it first.",
                code="KAROO_RETRY_NOT_AVAILABLE",
                status_code=409,
            )
        target_failed = latest
        if failed_export_id is not None:
            candidate = self.store.get_karoo_workout_export(failed_export_id)
            identity = (
                plan_id,
                version["version_id"],
                generation["generation_id"],
                review["session_key"],
                review["session_id"],
                workout_id,
                review["source_hash"],
            )
            if candidate is None or (
                candidate.get("plan_id"),
                candidate.get("version_id"),
                candidate.get("generation_id"),
                candidate.get("session_key"),
                candidate.get("session_id"),
                candidate.get("workout_id"),
                candidate.get("source_hash"),
            ) != identity:
                raise PlanValidationError(
                    "Only the latest failed export attempt for this reviewed workout can be retried.",
                    code="KAROO_RETRY_NOT_AVAILABLE",
                    status_code=409,
                )
            existing_retry = self.store.get_karoo_workout_export_retry(failed_export_id)
            if existing_retry is not None:
                if expected_revision not in {plan["revision"], existing_retry.get("confirmed_revision")}:
                    raise SaveConflict("saved plan revision does not match expected revision")
                return self._karoo_export_response(
                    plan_id, version_number, existing_retry, idempotent_replay=True
                )
            if latest["export_id"] != candidate["export_id"]:
                raise PlanValidationError(
                    "Only the latest failed export attempt for this reviewed workout can be retried.",
                    code="KAROO_RETRY_NOT_AVAILABLE",
                    status_code=409,
                )
            target_failed = candidate
        else:
            existing_retry = self.store.get_karoo_workout_export_retry(latest["export_id"])
            if existing_retry is not None:
                if expected_revision not in {plan["revision"], existing_retry.get("confirmed_revision")}:
                    raise SaveConflict("saved plan revision does not match expected revision")
                return self._karoo_export_response(
                    plan_id, version_number, existing_retry, idempotent_replay=True
                )
        if target_failed["status"] != "failed":
            if target_failed["status"] == "unknown":
                detail = (
                    "Outcome unknown is not retryable. Check Hammerhead on your Karoo before manual "
                    "reconciliation; no automatic retry was attempted."
                )
            elif target_failed["status"] == "sending":
                detail = "An export attempt is still in flight; no retry was started."
            else:
                detail = "A staged export already exists; no retry was started."
            raise PlanValidationError(
                detail,
                code="KAROO_RETRY_NOT_FAILED",
                status_code=409,
                diagnostics=[{"code": "KAROO_RETRY_NOT_FAILED", "status": target_failed["status"]}],
            )
        if plan["revision"] != expected_revision:
            raise SaveConflict("saved plan revision does not match expected revision")
        adapter = self._require_karoo_export_adapter()
        export = self._new_karoo_export_attempt(
            plan=plan,
            version=version,
            generation=generation,
            review=review,
            plan_id=plan_id,
            workout_id=workout_id,
            expected_revision=expected_revision,
            retry_of_export_id=target_failed["export_id"],
        )
        try:
            self.store.begin_karoo_workout_export_retry(
                plan_id,
                expected_revision,
                failed_export_id=target_failed["export_id"],
                export=export,
            )
        except SaveConflict:
            existing_retry = self.store.get_karoo_workout_export_retry(target_failed["export_id"])
            if existing_retry is not None:
                current_plan = self.store.get_saved_plan(plan_id)
                if expected_revision in {
                    current_plan.get("revision"),
                    existing_retry.get("confirmed_revision"),
                }:
                    return self._karoo_export_response(
                        plan_id, version_number, existing_retry, idempotent_replay=True
                    )
            raise
        return self._send_karoo_export_attempt(
            plan_id=plan_id,
            version_number=version_number,
            review=review,
            adapter=adapter,
            export=export,
        )

    def _karoo_export_response(
        self,
        plan_id: str,
        version_number: int,
        export: dict[str, Any],
        *,
        idempotent_replay: bool,
    ) -> dict[str, Any]:
        plan = self.store.get_saved_plan(plan_id)
        version = self.store.get_plan_version(plan_id, version_number)
        self._validate_contract("saved-plan", plan, code="SAVED_PLAN_CONTRACT_INVALID", label="saved plan")
        self._validate_contract("plan-version", version, code="PLAN_VERSION_CONTRACT_INVALID", label="plan version")
        return {
            "plan": deepcopy(plan),
            "current_version": deepcopy(version),
            "latest_generation": self._latest_generation_for_version(plan, version),
            "karoo_exports": self._karoo_exports_for_version(plan, version),
            "export": self._karoo_export_projection(
                export, plan, version, matches_current_source=True
            ),
            "idempotent_replay": bool(idempotent_replay),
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
        feedback = self._session_feedback_for_version(plan["plan_id"], version)
        return {
            "scheduling_result": deepcopy(result),
            "assessment_placeholders": deepcopy(placeholders),
            "plan": deepcopy(plan),
            "current_version": deepcopy(version),
            "session_feedback": deepcopy(feedback),
            "latest_generation": self._latest_generation_for_version(plan, version),
            "karoo_exports": self._karoo_exports_for_version(plan, version),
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
            identity_seed=self._identity_seed_for_version(
                plan_id,
                plan,
                current_version,
                rule_set,
            ),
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
        old_feedback = self._session_feedback_for_version(plan_id, current_version)
        new_confirmed_identities = {
            _session_identity_key(placement)
            for placement in _confirmed_placements(result)
        }
        carried_feedback: list[dict[str, Any]] = []
        for old in old_feedback:
            identity = deepcopy(old["session_identity"])
            if _session_identity_key(identity) not in new_confirmed_identities:
                continue
            carried: dict[str, Any] = {
                "contract_version": "0.1.0",
                "feedback_id": self.new_id(),
                "plan_id": plan_id,
                "version_id": version_id,
                "version_number": version_number,
                "rider_id": plan["rider_id"],
                "session_identity": identity,
                "status": old["status"],
                "source": "manual",
                "source_version_id": old["source_version_id"],
                "source_version_number": old["source_version_number"],
                "created_at": old["created_at"],
                "updated_at": now,
            }
            if "rpe" in old:
                carried["rpe"] = old["rpe"]
            self._validate_contract(
                "session-feedback",
                carried,
                code="SESSION_FEEDBACK_CONTRACT_INVALID",
                label="carried session feedback",
            )
            carried_feedback.append(carried)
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
            carried_feedback=carried_feedback,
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
            identity_seed=self._identity_seed_for_version(
                plan_id,
                plan,
                current_version,
                rule_set,
            ),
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

    def generate_draft(self, plan_id: str, payload: Any) -> dict[str, Any]:
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanValidationError("plan_id must be a non-empty string.", code="invalid_plan_id", status_code=400)
        body = self._validate_envelope(self._require_object(payload, "request body"), GENERATE_BODY_KEYS)
        expected_revision = body.get("expected_revision")
        if expected_revision is None:
            raise PlanValidationError(
                "expected_revision is required to prevent lost updates.",
                code="MISSING_EXPECTED_REVISION",
                status_code=400,
            )
        if not isinstance(expected_revision, int) or isinstance(expected_revision, bool):
            raise PlanValidationError("expected_revision must be an integer.", code="INVALID_EXPECTED_REVISION", status_code=400)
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
        actual_reference = current_version.get("rule_set_reference", {})
        if (
            actual_reference.get("rule_set_id"),
            actual_reference.get("rule_set_version"),
            actual_reference.get("content_hash"),
        ) != (
            rule_set.get("rule_set_id"),
            rule_set.get("version"),
            rule_set.get("content_hash"),
        ):
            raise PlanValidationError(
                "Saved plan rule-set reference no longer matches the loaded rule fixture.",
                code="RULE_SET_REFERENCE_MISMATCH",
                diagnostics=[{"code": "RULE_SET_REFERENCE_MISMATCH", "message": "saved plan rule set mismatch"}],
                status_code=409,
            )
        result = current_version["scheduling_result"]
        confirmed_placements = _confirmed_placements(result)
        if not confirmed_placements:
            raise PlanValidationError(
                "At least one confirmed calendar placement is required to generate a draft.",
                code="RESOLVED_SLOTS_REQUIRED",
                diagnostics=[{"code": "RESOLVED_SLOTS_REQUIRED", "message": "no confirmed placements"}],
                status_code=422,
            )
        identity_seed = self._identity_seed_for_version(plan_id, plan, current_version, rule_set)
        try:
            outcome = generate_draft_from_saved_plan(
                submission=submission,
                plan_id=plan_id,
                version=current_version,
                result=result,
                confirmed_placements=confirmed_placements,
                rule_set=rule_set,
                identity_seed=identity_seed,
                validators=self.validators,
            )
        except GenerationError as error:
            raise PlanValidationError(
                str(error),
                code=error.code,
                diagnostics=error.diagnostics,
                status_code=error.status_code,
            ) from error
        placeholders = current_version.get("assessment_placeholders") or _assessment_placeholders(rule_set)
        now = self.now()
        generation = {
            "generation_id": self.new_id(),
            "plan_id": plan_id,
            "version_id": current_version["version_id"],
            "version_number": current_version["version_number"],
            "rider_id": plan["rider_id"],
            "engine_input": deepcopy(outcome.engine_input),
            "engine_output": deepcopy(outcome.engine_output),
            "input_hash": outcome.input_hash,
            "scheduling_input_hash": outcome.scheduling_input_hash,
            "actionability_assessment": {
                "actionable": outcome.actionability.actionable,
                "blockers": deepcopy(outcome.actionability.blockers),
                "diagnostic_classifications": deepcopy(outcome.actionability.diagnostic_classifications),
            },
            "created_at": now,
        }
        stored_plan = self.store.save_plan_generation(
            plan_id,
            expected_revision,
            generation=generation,
        )
        stored_version = self.store.get_plan_version(plan_id, stored_plan["current_version_number"])
        response = self._response_payload(
            result=stored_version["scheduling_result"],
            placeholders=placeholders,
            plan=stored_plan,
            version=stored_version,
            rule_set=rule_set,
        )
        response["generation"] = deepcopy(response["latest_generation"])
        return response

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
        return {
            "plan": plan,
            "current_version": current_version,
            "session_feedback": self._session_feedback_for_version(plan_id, current_version),
            "latest_generation": self._latest_generation_for_version(plan, current_version),
            "karoo_exports": self._karoo_exports_for_version(plan, current_version),
        }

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
            "session_feedback": self._session_feedback_for_version(plan_id, version),
            "latest_generation": self._latest_generation_for_version(plan, version),
            "karoo_exports": self._karoo_exports_for_version(plan, version),
        }

    def save_session_feedback(self, plan_id: str, payload: Any) -> dict[str, Any]:
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanValidationError("plan_id must be a non-empty string.", code="invalid_plan_id", status_code=400)
        body = self._validate_envelope(self._require_object(payload, "request body"), SESSION_FEEDBACK_BODY_KEYS)
        for required in ("session_identity", "status", "expected_revision"):
            if required not in body:
                raise PlanValidationError(
                    f"{required} is required.",
                    code=f"missing_{required}",
                    status_code=400,
                )
        expected_revision = body["expected_revision"]
        if not isinstance(expected_revision, int) or isinstance(expected_revision, bool):
            raise PlanValidationError(
                "expected_revision must be an integer.",
                code="INVALID_EXPECTED_REVISION",
                status_code=400,
            )
        status = body["status"]
        if not isinstance(status, str) or status not in FEEDBACK_STATUSES:
            raise PlanValidationError(
                "Session status must be one of: scheduled, completed, skipped, missed.",
                code="INVALID_SESSION_STATUS",
                status_code=422,
            )
        clear_rpe = body.get("clear_rpe", False)
        if not isinstance(clear_rpe, bool):
            raise PlanValidationError(
                "clear_rpe must be a boolean when provided.",
                code="INVALID_CLEAR_RPE",
                status_code=422,
            )
        if clear_rpe and "rpe" in body:
            raise PlanValidationError(
                "Provide either rpe or clear_rpe, not both.",
                code="RPE_CLEAR_CONFLICT",
                status_code=422,
            )
        if "rpe" in body:
            rpe_value = body["rpe"]
            if (
                not isinstance(rpe_value, int)
                or isinstance(rpe_value, bool)
                or not 1 <= rpe_value <= 10
            ):
                raise PlanValidationError(
                    "RPE must be a whole number from 1 through 10.",
                    code="INVALID_RPE",
                    status_code=422,
                )
        identity = self._normalize_session_identity(body["session_identity"])
        plan = self.store.get_saved_plan(plan_id)
        if plan["revision"] != expected_revision:
            raise SaveConflict("saved plan revision does not match expected revision")
        current_version = self.store.get_plan_version(plan_id, plan["current_version_number"])
        result = current_version["scheduling_result"]
        confirmed = {
            _session_identity_key(placement)
            for placement in _confirmed_placements(result)
        }
        identity_key = _session_identity_key(identity)
        if identity_key not in confirmed:
            known_placement = any(
                (
                    alternative.get("alternative_id") == identity.get("alternative_id")
                    and alternative.get("session_key") == identity["session_key"]
                )
                for alternative in (result.get("placement_alternatives") or [])
            ) or any(
                (
                    slot.get("slot_id") == identity.get("slot_id")
                    and slot.get("session_key") == identity["session_key"]
                )
                for slot in (result.get("planned_slots") or [])
            )
            if known_placement:
                raise PlanValidationError(
                    "Only confirmed calendar placements can receive session feedback; this placement is pending, declined, or otherwise unconfirmed.",
                    code="PLACEMENT_NOT_CONFIRMED",
                    diagnostics=[{"code": "PLACEMENT_NOT_CONFIRMED", "message": "placement is not confirmed"}],
                    status_code=422,
                )
            raise PlanValidationError(
                "Session reference is not a confirmed placement of this saved plan version.",
                code="INVALID_SESSION_REFERENCE",
                diagnostics=[{"code": "INVALID_SESSION_REFERENCE", "message": "unknown session reference"}],
                status_code=422,
            )
        existing_records = self._session_feedback_for_version(plan_id, current_version)
        existing = next(
            (
                item for item in existing_records
                if _session_identity_key(item["session_identity"]) == identity_key
            ),
            None,
        )
        now = self.now()
        feedback: dict[str, Any] = {
            "contract_version": "0.1.0",
            "feedback_id": existing["feedback_id"] if existing is not None else self.new_id(),
            "plan_id": plan_id,
            "version_id": current_version["version_id"],
            "version_number": current_version["version_number"],
            "rider_id": plan["rider_id"],
            "session_identity": identity,
            "status": status,
            "source": "manual",
            "source_version_id": existing["source_version_id"] if existing is not None else current_version["version_id"],
            "source_version_number": existing["source_version_number"] if existing is not None else current_version["version_number"],
            "created_at": existing["created_at"] if existing is not None else now,
            "updated_at": now,
        }
        if clear_rpe:
            pass
        elif "rpe" in body:
            feedback["rpe"] = body["rpe"]
        elif existing is not None and "rpe" in existing:
            feedback["rpe"] = existing["rpe"]
        self._validate_contract(
            "session-feedback",
            feedback,
            code="SESSION_FEEDBACK_CONTRACT_INVALID",
            label="session feedback",
        )
        stored_plan = self.store.save_session_feedback(plan_id, expected_revision, feedback=feedback)
        stored_version = self.store.get_plan_version(plan_id, stored_plan["current_version_number"])
        rule_set = self._load_rule_set()
        return self._response_payload(
            result=stored_version["scheduling_result"],
            placeholders=stored_version.get("assessment_placeholders") or [],
            plan=stored_plan,
            version=stored_version,
            rule_set=rule_set,
        )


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

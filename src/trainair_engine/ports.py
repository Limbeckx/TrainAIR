"""Narrow storage ports and explicit ownership errors."""

from __future__ import annotations

from typing import Any, Protocol


class StorageError(RuntimeError):
    pass


class OwnershipError(StorageError):
    pass


class RuleSetNotFound(StorageError):
    pass


class PlanNotFound(StorageError):
    pass


class SubmissionNotFound(StorageError):
    pass


class SaveConflict(StorageError):
    """Raised when an optimistic revision/version check fails."""


class RuleSetStore(Protocol):
    def save_rule_set(self, rule_set: dict[str, Any]) -> None: ...
    def get_rule_set(self, rule_set_id: str) -> dict[str, Any]: ...


class PlanStore(Protocol):
    def save_plan(self, plan: dict[str, Any]) -> None: ...
    def get_plan(self, plan_id: str) -> dict[str, Any]: ...


class SavedPlanStore(Protocol):
    """Persistence port for the single-rider local saved-plan application."""

    def save_onboarding_submission(self, submission: dict[str, Any]) -> dict[str, Any]: ...
    def get_onboarding_submission(self, submission_id: str) -> dict[str, Any]: ...
    def create_saved_plan(self, plan: dict[str, Any], version: dict[str, Any], *, submission: dict[str, Any], planning_request: dict[str, Any], result: dict[str, Any], decisions: dict[str, Any]) -> dict[str, Any]: ...
    def update_saved_plan_decisions(self, plan_id: str, expected_revision: int, *, version: dict[str, Any], result: dict[str, Any], decisions: dict[str, Any]) -> dict[str, Any]: ...
    def create_plan_version(self, plan_id: str, *, expected_revision: int, expected_version_number: int, plan: dict[str, Any], version: dict[str, Any], submission: dict[str, Any], planning_request: dict[str, Any], result: dict[str, Any], decisions: dict[str, Any], carried_feedback: list[dict[str, Any]] | None = None) -> dict[str, Any]: ...
    def list_session_feedback(self, plan_id: str, version_id: str) -> list[dict[str, Any]]: ...
    def save_session_feedback(self, plan_id: str, expected_revision: int, *, feedback: dict[str, Any]) -> dict[str, Any]: ...
    def save_plan_generation(self, plan_id: str, expected_revision: int, *, generation: dict[str, Any]) -> dict[str, Any]: ...
    def get_latest_plan_generation(self, plan_id: str, version_id: str) -> dict[str, Any] | None: ...
    def list_saved_plans(self) -> list[dict[str, Any]]: ...
    def get_saved_plan(self, plan_id: str) -> dict[str, Any]: ...
    def get_plan_version(self, plan_id: str, version_number: int) -> dict[str, Any]: ...

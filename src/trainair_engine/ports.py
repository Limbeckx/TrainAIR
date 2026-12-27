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


class RuleSetStore(Protocol):
    def save_rule_set(self, rule_set: dict[str, Any]) -> None: ...
    def get_rule_set(self, rule_set_id: str) -> dict[str, Any]: ...


class PlanStore(Protocol):
    def save_plan(self, plan: dict[str, Any]) -> None: ...
    def get_plan(self, plan_id: str) -> dict[str, Any]: ...

"""The only executable storage adapter in this foundation PR."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from .ports import OwnershipError, PlanNotFound, RuleSetNotFound, StorageError


class InMemorySyntheticStore:
    """Synthetic, process-local storage scoped to one rider; not production storage."""

    def __init__(self, rider_id: str):
        self.rider_id = rider_id
        self._rule_sets: dict[str, dict[str, Any]] = {}
        self._plans: dict[str, dict[str, Any]] = {}

    def _check_owner(self, record: dict[str, Any]) -> None:
        if record.get("rider_id") != self.rider_id:
            raise OwnershipError("record belongs to a different synthetic rider")

    def save_rule_set(self, rule_set: dict[str, Any]) -> None:
        if rule_set.get("ownership_type") != "rider":
            raise OwnershipError("shared rule-set persistence is not implemented; sharing model is open")
        self._check_owner(rule_set)
        self._rule_sets[rule_set["rule_set_id"]] = deepcopy(rule_set)

    def get_rule_set(self, rule_set_id: str) -> dict[str, Any]:
        record = self._rule_sets.get(rule_set_id)
        if record is None:
            raise RuleSetNotFound(rule_set_id)
        self._check_owner(record)
        return deepcopy(record)

    def save_plan(self, plan: dict[str, Any]) -> None:
        if plan.get("status") == "blocked" or "plan_id" not in plan:
            raise StorageError("blocked results have no approved plan identity")
        self._check_owner(plan)
        self._plans[plan["plan_id"]] = deepcopy(plan)

    def get_plan(self, plan_id: str) -> dict[str, Any]:
        record = self._plans.get(plan_id)
        if record is None:
            raise PlanNotFound(plan_id)
        self._check_owner(record)
        return deepcopy(record)

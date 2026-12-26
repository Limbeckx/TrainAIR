from copy import deepcopy

import pytest

from trainair_engine.in_memory import InMemorySyntheticStore
from trainair_engine.ports import OwnershipError, PlanNotFound, RuleSetNotFound


def test_in_memory_adapter_is_scoped_to_one_synthetic_rider(engine_input, rule_set):
    store = InMemorySyntheticStore(rider_id=engine_input["rider_id"])
    store.save_rule_set(rule_set)
    assert store.get_rule_set(rule_set["rule_set_id"]) == rule_set


def test_another_rider_cannot_read_or_write_records(engine_input, rule_set):
    store = InMemorySyntheticStore(rider_id=engine_input["rider_id"])
    store.save_rule_set(rule_set)
    other_store = InMemorySyntheticStore(rider_id="22222222-2222-4222-8222-222222222222")
    with pytest.raises(OwnershipError):
        other_store.save_rule_set(deepcopy(rule_set))
    with pytest.raises(RuleSetNotFound):
        other_store.get_rule_set(rule_set["rule_set_id"])


def test_missing_records_have_explicit_errors(rule_set):
    store = InMemorySyntheticStore(rider_id=rule_set["rider_id"])
    with pytest.raises(RuleSetNotFound):
        store.get_rule_set(rule_set["rule_set_id"])
    with pytest.raises(PlanNotFound):
        store.get_plan("77777777-7777-4777-8777-777777777777")


def test_plan_ownership_is_enforced(canonical_input, complete_rule_set):
    from trainair_engine.engine import generate_plan

    result = generate_plan(canonical_input, complete_rule_set)
    store = InMemorySyntheticStore(rider_id=canonical_input["rider_id"])
    store.save_plan(result)
    assert store.get_plan(result["plan_id"]) == result
    other = InMemorySyntheticStore(rider_id="22222222-2222-4222-8222-222222222222")
    with pytest.raises(PlanNotFound):
        other.get_plan(result["plan_id"])

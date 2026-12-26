"""Regression tests for the independent engine review blockers.

All identifiers and numeric values are synthetic test data. The checked-in rule
files are exercised through the public loader and validated application facade.
"""

from __future__ import annotations

from copy import deepcopy
import importlib
import json
from pathlib import Path

import pytest

from trainair_engine.adaptation import (
    assert_no_automatic_adaptation,
    make_pending_plan_change_proposal,
)
from trainair_engine.canonical import canonical_hash
from trainair_engine.engine import generate_plan
from trainair_engine.models import InputContractError
from trainair_engine.rules import RuleSetError, validate_rule_set
from trainair_rules import load_rule_set

ROOT = Path(__file__).resolve().parents[2]
RULE_DIR = ROOT / "docs" / "engine" / "rules"
RULE_PATHS = sorted(
    path for path in RULE_DIR.rglob("*.json") if path.name != "rule-set.schema.json"
)
RIDER_A = "11111111-1111-4111-8111-111111111111"
SESSION_A = "88888888-8888-4888-8888-888888888888"
PLAN_A = "77777777-7777-4777-8777-777777777777"
PROPOSAL_A = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
CREATED_A = "2026-12-26T11:10:00Z"


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _validated_engine():
    module = importlib.import_module("trainair_contracts")
    facade_class = getattr(module, "ValidatedEngine", None)
    assert facade_class is not None, "validated application facade is missing"
    return facade_class()


def _input_for_rule_set(engine_input, rule_set):
    value = deepcopy(engine_input)
    value["rider_id"] = rule_set.get("rider_id", value["rider_id"])
    value["goal"]["rider_id"] = value["rider_id"]
    value["rule_set_reference"] = {
        "rule_set_id": rule_set["rule_set_id"],
        "version": rule_set["version"],
        "content_hash": rule_set["content_hash"],
    }
    return value


def _rehash(value):
    value["content_hash"] = canonical_hash(value)
    return value


def _output_examples():
    examples = _read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")
    generated = deepcopy(examples["engine-output"][0])
    blocked = deepcopy(examples["engine-output"][-1])
    blocked.pop("sessions", None)
    return generated, blocked


def test_validated_facade_generates_and_enforces_input_contract(canonical_input, complete_rule_set):
    facade = _validated_engine()
    result = facade.generate_plan(canonical_input, complete_rule_set)
    assert result["status"] == "generated"

    invalid = deepcopy(canonical_input)
    invalid["recent_riding"]["ui_theme"] = "dark"
    with pytest.raises(InputContractError):
        facade.generate_plan(invalid, complete_rule_set)


def test_validated_facade_rejects_invalid_rules_before_planner(canonical_input, complete_rule_set, monkeypatch):
    facade = _validated_engine()
    invalid = deepcopy(complete_rule_set)
    invalid["rules"]["prototype"]["required_numeric_rules"]["weekly_progression_percent"]["value"] = "5"
    _rehash(invalid)
    called = []
    monkeypatch.setattr("trainair_contracts._generate_core_plan", lambda *args, **kwargs: called.append(True))
    with pytest.raises(RuleSetError):
        facade.generate_plan(canonical_input, invalid)
    assert called == []


def test_validated_facade_enforces_output_contract(canonical_input, complete_rule_set, monkeypatch):
    facade = _validated_engine()
    monkeypatch.setattr("trainair_contracts._generate_core_plan", lambda *args, **kwargs: {"status": "blocked"})
    with pytest.raises(InputContractError):
        facade.generate_plan(canonical_input, complete_rule_set)


@pytest.mark.parametrize("path", RULE_PATHS, ids=lambda path: path.name)
def test_checked_in_rule_file_preserves_stored_hash(path):
    stored = _read(path)
    loaded = load_rule_set(path)
    assert loaded["content_hash"] == stored["content_hash"]
    assert loaded["content_hash"] == canonical_hash(loaded)


def test_loader_rejects_missing_stored_hash(tmp_path):
    value = _read(RULE_PATHS[0])
    del value["content_hash"]
    path = tmp_path / "missing-hash.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(RuleSetError) as error:
        load_rule_set(path)
    assert error.value.code == "INVALID_CONTENT_HASH"
    assert "content_hash" in str(error.value)


def test_loader_rejects_mismatched_stored_hash_without_rewriting(tmp_path):
    value = _read(RULE_PATHS[0])
    value["content_hash"] = "sha256:" + "0" * 64
    path = tmp_path / "wrong-hash.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(RuleSetError, match="content_hash"):
        load_rule_set(path)
    assert _read(path)["content_hash"] == "sha256:" + "0" * 64


@pytest.mark.parametrize("bad_value", ["5", True, None])
def test_numeric_rule_value_rejects_non_numbers(complete_rule_set, bad_value):
    value = deepcopy(complete_rule_set)
    value["rules"]["prototype"]["required_numeric_rules"]["weekly_progression_percent"]["value"] = bad_value
    _rehash(value)
    with pytest.raises(RuleSetError, match="value"):
        validate_rule_set(value)


@pytest.mark.parametrize("field", ["week", "repeats", "work_seconds", "rest_seconds", "volume_reduction_percent", "weekly_distance_increase_meters"])
@pytest.mark.parametrize("bad_value", ["1", True])
def test_numeric_rule_details_reject_strings_and_bools(complete_rule_set, field, bad_value):
    value = deepcopy(complete_rule_set)
    numeric = value["rules"]["prototype"]["required_numeric_rules"]
    target = numeric["recovery_week"] if field in {"week", "volume_reduction_percent"} else numeric["interval_dose"]
    if field == "weekly_distance_increase_meters":
        target = numeric["long_ride_progression"]
    target[field] = bad_value
    _rehash(value)
    with pytest.raises(RuleSetError, match=field):
        validate_rule_set(value)


@pytest.mark.parametrize("bad_status", [123, None, [], {}, "unknown"])
def test_validation_status_is_validated_without_attribute_error(complete_rule_set, bad_status):
    value = deepcopy(complete_rule_set)
    value["validation_status"] = bad_status
    _rehash(value)
    with pytest.raises(RuleSetError):
        validate_rule_set(value)


@pytest.mark.parametrize("mutation", ["plan_object", "missing_target", "bool_target", "string_duration", "bad_ranges", "null_plan", "null_target"])
def test_malformed_planner_fields_raise_controlled_rule_set_error(complete_rule_set, mutation):
    value = deepcopy(complete_rule_set)
    prototype = value["rules"]["prototype"]
    if mutation == "plan_object":
        prototype["synthetic_plan"] = {}
    elif mutation == "missing_target":
        del prototype["synthetic_plan"][0]["target_power_range"]
    elif mutation == "bool_target":
        prototype["synthetic_plan"][0]["target_power_range"]["low"] = True
    elif mutation == "string_duration":
        prototype["synthetic_plan"][0]["duration_minutes"] = "45"
    elif mutation == "bad_ranges":
        prototype["boundary_policy"]["ranges"] = {}
    elif mutation == "null_plan":
        prototype["synthetic_plan"] = None
    elif mutation == "null_target":
        prototype["synthetic_plan"][0]["target_power_range"] = None
    _rehash(value)
    with pytest.raises(RuleSetError):
        validate_rule_set(value)


def test_complete_checked_in_fixture_has_explicit_zone_ranges():
    complete_path = next(path for path in RULE_PATHS if "complete" in path.name)
    value = load_rule_set(complete_path)
    ranges = value["rules"]["prototype"]["boundary_policy"]["ranges"]
    assert ranges
    assert {item["zone"] for item in ranges} == {1, 2, 3, 4, 5, 6, 7}
    assert next(item for item in ranges if item["zone"] == 3)["label"] == "tempo"
    assert next(item for item in ranges if item["zone"] == 4)["label"] == "lactate threshold"
    assert next(item for item in ranges if item["zone"] == 5)["label"] == "VO2 max"
    assert next(item for item in ranges if item["zone"] == 6)["label"] == "anaerobic capacity"
    assert next(item for item in ranges if item["zone"] == 7)["label"] == "neuromuscular power"
    for path in RULE_PATHS:
        if path != complete_path:
            blocked = _read(path)
            assert "ranges" not in blocked["rules"]["prototype"]["boundary_policy"]


def test_every_checked_in_rule_file_works_through_loader_and_validated_engine(engine_input, contract_validator):
    assert RULE_PATHS
    for path in RULE_PATHS:
        rules = load_rule_set(path)
        result = _validated_engine().generate_plan(_input_for_rule_set(engine_input, rules), rules)
        expected_status = "generated" if rules["rules"]["prototype"]["activation"] == "test_only" else "blocked"
        assert result["status"] == expected_status, path
        assert not list(contract_validator("engine-output").iter_errors(result)), path
        if expected_status == "blocked":
            assert "sessions" not in result, path
            assert "plan_id" not in result, path
            assert "workouts" not in result, path
        else:
            assert result["sessions"], path
            assert result["workouts"], path


@pytest.mark.parametrize("field", ["plan_id", "plan_version", "sessions", "workouts"])
def test_output_schema_blocked_branch_forbids_plan_and_session_fields(field, contract_validator):
    _, blocked = _output_examples()
    blocked[field] = [] if field in {"sessions", "workouts"} else PLAN_A
    assert not contract_validator("engine-output").is_valid(blocked), field


@pytest.mark.parametrize("field", ["plan_id", "plan_version"])
def test_output_schema_generated_branch_requires_plan_identity(field, contract_validator):
    generated, _ = _output_examples()
    del generated[field]
    assert not contract_validator("engine-output").is_valid(generated), field


@pytest.mark.parametrize("status", [None, "unknown"])
def test_output_schema_missing_or_unknown_status_cannot_bypass(status, contract_validator):
    generated, _ = _output_examples()
    if status is None:
        del generated["status"]
    else:
        generated["status"] = status
    assert not contract_validator("engine-output").is_valid(generated)


@pytest.mark.parametrize("field", ["ftp_source", "ftp_method", "ftp_date"])
def test_input_schema_requires_ftp_provenance_with_ftp_watts(field, contract_validator):
    value = deepcopy(_read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")["engine-input"][0])
    value["fitness_metrics"].update({
        "ftp_source": "synthetic_field_test",
        "ftp_method": "synthetic_method",
        "ftp_date": "2027-01-01",
    })
    assert contract_validator("engine-input").is_valid(value)
    del value["fitness_metrics"][field]
    assert not contract_validator("engine-input").is_valid(value), field


def test_input_schema_does_not_substitute_critical_power(contract_validator):
    value = deepcopy(_read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")["engine-input"][0])
    value["fitness_metrics"] = {"critical_power_watts": 260}
    assert not contract_validator("engine-input").is_valid(value)


@pytest.mark.parametrize("report_type", ["pain", "illness", "reschedule"])
def test_adaptation_uses_existing_feedback_contract_and_validates_proposal(report_type, contract_validator):
    examples = _read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")
    feedback = next(item for item in examples["rider-feedback"] if item["report_type"] == report_type)
    feedback = deepcopy(feedback)
    feedback["context"] = {"session_id": SESSION_A}
    assert contract_validator("rider-feedback").is_valid(feedback)
    approved_plan = {
        "rider_id": RIDER_A,
        "plan_id": PLAN_A,
        "plan_version": "1",
        "synthetic": True,
    }
    before = deepcopy(approved_plan)
    proposal = make_pending_plan_change_proposal(
        feedback,
        approved_plan,
        proposal_id=PROPOSAL_A,
        created_at=CREATED_A,
    )
    assert approved_plan == before
    assert proposal["proposal_status"] == "pending"
    assert not list(contract_validator("plan-change-proposal").iter_errors(proposal))
    marker = assert_no_automatic_adaptation(feedback, approved_plan)
    assert marker["proposal_status"] == "pending"
    assert approved_plan == before


def test_adaptation_rejects_activity_only_feedback_for_session_proposal(contract_validator):
    examples = _read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")
    feedback = deepcopy(next(item for item in examples["rider-feedback"] if item["report_type"] == "pain"))
    assert contract_validator("rider-feedback").is_valid(feedback)
    approved_plan = {"rider_id": RIDER_A, "plan_id": PLAN_A, "plan_version": "1", "synthetic": True}
    with pytest.raises(ValueError, match="session_id"):
        make_pending_plan_change_proposal(feedback, approved_plan, proposal_id=PROPOSAL_A, created_at=CREATED_A)


def test_application_adaptation_wrapper_validates_existing_contracts(contract_validator):
    from trainair_contracts import make_validated_plan_change_proposal

    examples = _read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")
    feedback = deepcopy(next(item for item in examples["rider-feedback"] if item["report_type"] == "reschedule"))
    approved_plan = {"rider_id": RIDER_A, "plan_id": PLAN_A, "plan_version": "1", "synthetic": True}
    proposal = make_validated_plan_change_proposal(
        feedback,
        approved_plan,
        proposal_id=PROPOSAL_A,
        created_at=CREATED_A,
        validators={"rider-feedback": contract_validator("rider-feedback"), "plan-change-proposal": contract_validator("plan-change-proposal")},
    )
    assert proposal["proposed_changes"][0]["new_date"] == "2026-12-28"
    assert contract_validator("plan-change-proposal").is_valid(proposal)


@pytest.mark.parametrize("mutation", ["assessment_timing", "assessment_status", "family_entry"])
def test_malformed_rule_metadata_raises_controlled_rule_set_error(complete_rule_set, mutation):
    value = deepcopy(complete_rule_set)
    prototype = value["rules"]["prototype"]
    if mutation == "assessment_timing":
        del prototype["assessments"][0]["timing"]
    elif mutation == "assessment_status":
        prototype["assessments"][0]["status"] = ["confirmed"]
    else:
        prototype["session_families"][0] = "recovery"
    _rehash(value)
    with pytest.raises(RuleSetError):
        validate_rule_set(value)


@pytest.mark.parametrize("value", [None, [], "bad", 123])
def test_malformed_input_envelope_raises_input_contract_error(value):
    with pytest.raises(InputContractError):
        from trainair_engine.models import validate_engine_input_shape
        validate_engine_input_shape(value)


def test_adaptation_accepts_existing_contract_feedback_without_synthetic_marker(contract_validator):
    examples = _read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")
    feedback = deepcopy(next(item for item in examples["rider-feedback"] if item["report_type"] == "pain"))
    feedback["context"] = {"session_id": SESSION_A}
    assert contract_validator("rider-feedback").is_valid(feedback)
    approved_plan = {"rider_id": RIDER_A, "plan_id": PLAN_A, "plan_version": "1"}
    before = deepcopy(approved_plan)
    proposal = make_pending_plan_change_proposal(
        feedback,
        approved_plan,
        proposal_id=PROPOSAL_A,
        created_at=CREATED_A,
    )
    assert approved_plan == before
    assert contract_validator("plan-change-proposal").is_valid(proposal)
    assert assert_no_automatic_adaptation(feedback, approved_plan)["proposal_status"] == "pending"
    assert approved_plan == before


def test_no_mutation_marker_accepts_activity_only_existing_feedback(contract_validator):
    examples = _read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")
    feedback = deepcopy(next(item for item in examples["rider-feedback"] if item["report_type"] == "pain"))
    assert contract_validator("rider-feedback").is_valid(feedback)
    approved_plan = {"rider_id": RIDER_A, "plan_id": PLAN_A, "plan_version": "1"}
    before = deepcopy(approved_plan)
    marker = assert_no_automatic_adaptation(feedback, approved_plan)
    assert marker["proposal_status"] == "pending"
    assert approved_plan == before
    with pytest.raises(ValueError, match="session_id"):
        make_pending_plan_change_proposal(
            feedback,
            approved_plan,
            proposal_id=PROPOSAL_A,
            created_at=CREATED_A,
        )


def test_no_mutation_marker_accepts_existing_rpe_feedback(contract_validator):
    examples = _read(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")
    feedback = deepcopy(next(item for item in examples["rider-feedback"] if item["report_type"] == "rpe"))
    assert contract_validator("rider-feedback").is_valid(feedback)
    approved_plan = {"rider_id": RIDER_A, "plan_id": PLAN_A, "plan_version": "1"}
    before = deepcopy(approved_plan)
    assert assert_no_automatic_adaptation(feedback, approved_plan)["proposal_status"] == "pending"
    assert approved_plan == before


def test_no_mutation_marker_preserves_legacy_trigger_contract():
    feedback = {"rider_id": RIDER_A, "trigger": "missed_session", "synthetic": True}
    approved_plan = {"rider_id": RIDER_A, "plan_id": PLAN_A, "plan_version": "1"}
    before = deepcopy(approved_plan)
    assert assert_no_automatic_adaptation(feedback, approved_plan)["proposal_status"] == "pending"
    assert approved_plan == before


@pytest.mark.parametrize("metrics", [[], {"ftp_watts": True}, {"ftp_watts": "250"}])
def test_malformed_nested_input_raises_input_contract_error(canonical_input, complete_rule_set, metrics):
    invalid = deepcopy(canonical_input)
    invalid["fitness_metrics"] = metrics
    with pytest.raises(InputContractError):
        generate_plan(invalid, complete_rule_set)


@pytest.mark.parametrize("activation,status", [("test_only", "draft_unresolved"), ("blocked", "test_only_complete")])
def test_activation_and_validation_status_cannot_bypass_fail_closed(canonical_input, complete_rule_set, activation, status):
    value = deepcopy(complete_rule_set)
    value["rules"]["prototype"]["activation"] = activation
    value["validation_status"] = status
    _rehash(value)
    with pytest.raises(RuleSetError):
        generate_plan(canonical_input, value)


@pytest.mark.parametrize("field", ["synthetic_plan", "target_power_ranges"])
def test_blocked_rule_set_rejects_explicit_null_planner_fields(rule_set, field):
    value = deepcopy(rule_set)
    value["rules"]["prototype"][field] = None
    _rehash(value)
    with pytest.raises(RuleSetError):
        validate_rule_set(value)


def test_blocked_rule_set_rejects_explicit_null_zone_ranges(rule_set):
    value = deepcopy(rule_set)
    value["rules"]["prototype"]["boundary_policy"]["ranges"] = None
    _rehash(value)
    with pytest.raises(RuleSetError):
        validate_rule_set(value)


def test_rule_envelope_validation_status_accepts_existing_string_values(rule_set):
    value = deepcopy(rule_set)
    value["validation_status"] = "valid"
    _rehash(value)
    validate_rule_set(value)

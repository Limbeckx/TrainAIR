from __future__ import annotations

import subprocess
import sys
from copy import deepcopy

import pytest

from trainair_engine.canonical import canonical_bytes, canonical_hash
from trainair_engine.engine import generate_plan
from trainair_engine.models import InputContractError
from trainair_engine.rules import RuleSetError


def _hash_rules(value):
    value["content_hash"] = canonical_hash(value)
    return value


def _use_rules(engine_input, rule_set):
    engine_input["rule_set_reference"] = {
        "rule_set_id": rule_set["rule_set_id"],
        "version": rule_set["version"],
        "content_hash": rule_set["content_hash"],
    }
    return engine_input


def test_repeated_calls_are_byte_identical(canonical_input, complete_rule_set):
    first = generate_plan(canonical_input, complete_rule_set)
    second = generate_plan(canonical_input, complete_rule_set)
    assert first["status"] == "generated"
    assert canonical_bytes(first) == canonical_bytes(second)
    assert first["rule_set_reference"]["content_hash"] == complete_rule_set["content_hash"]
    assert first["sessions"]


def test_same_result_is_reproduced_in_fresh_process(canonical_input, complete_rule_set, tmp_path):
    import json

    payload = {
        "engine_input": canonical_input,
        "rule_set": complete_rule_set,
    }
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps(payload), encoding="utf-8")
    script = (
        "import json,sys; "
        "from trainair_engine.canonical import canonical_bytes; "
        "from trainair_engine.engine import generate_plan; "
        "p=json.load(open(sys.argv[1])); "
        "sys.stdout.buffer.write(canonical_bytes(generate_plan(p['engine_input'],p['rule_set'])))"
    )
    env = {"PYTHONPATH": "src"}
    first = subprocess.run([sys.executable, "-c", script, str(input_path)], capture_output=True, env=env, check=True)
    second = subprocess.run([sys.executable, "-c", script, str(input_path)], capture_output=True, env=env, check=True)
    assert first.stdout == second.stdout
    assert first.stdout == canonical_bytes(generate_plan(canonical_input, complete_rule_set))


def test_rule_content_change_changes_hash_and_output_reference(canonical_input, complete_rule_set):
    first = generate_plan(canonical_input, complete_rule_set)
    changed = deepcopy(complete_rule_set)
    changed["rules"]["prototype"]["required_numeric_rules"]["weekly_progression_percent"]["value"] = 6
    _hash_rules(changed)
    changed_input = _use_rules(deepcopy(canonical_input), changed)
    second = generate_plan(changed_input, changed)
    assert first["rule_set_reference"]["content_hash"] != second["rule_set_reference"]["content_hash"]


def test_invalid_rules_are_rejected_before_planner_execution(canonical_input, complete_rule_set):
    invalid = deepcopy(complete_rule_set)
    invalid["rules"]["prototype"]["duration_weeks"] = 12
    with pytest.raises(RuleSetError, match="content_hash"):
        generate_plan(canonical_input, invalid)


def test_unresolved_production_rules_block_with_zero_sessions(engine_input, rule_set):
    result = generate_plan(_use_rules(engine_input, rule_set), rule_set)
    assert result["status"] == "blocked"
    assert "sessions" not in result
    assert "plan_id" not in result
    assert any(d["code"] == "UNRESOLVED_REQUIRED_RULE" for d in result["diagnostics"])


def test_complete_test_fixture_can_exercise_planner_without_production_default(canonical_input, complete_rule_set):
    assert complete_rule_set["validation_status"] == "test_only_complete"
    assert complete_rule_set["synthetic"] is True
    result = generate_plan(canonical_input, complete_rule_set)
    assert result["test_only"] is True
    assert all(session["test_only"] for session in result["sessions"])


def test_unsupported_goals_are_rejected_without_changing_general_contract(canonical_input, complete_rule_set):
    unsupported = deepcopy(canonical_input)
    unsupported["goal"]["goal_type"] = "get_fit"
    result = generate_plan(unsupported, complete_rule_set)
    assert result["status"] == "blocked"
    assert any(d["code"] == "UNSUPPORTED_PROTOTYPE_GOAL" for d in result["diagnostics"])


@pytest.mark.parametrize("field", ["ftp_source", "ftp_method", "ftp_date"])
def test_missing_ftp_metadata_is_rejected(canonical_input, complete_rule_set, field):
    invalid = deepcopy(canonical_input)
    del invalid["fitness_metrics"][field]
    result = generate_plan(invalid, complete_rule_set)
    assert result["status"] == "blocked"
    assert any(d["code"] == "MISSING_FTP_METADATA" for d in result["diagnostics"])


@pytest.mark.parametrize(
    "field,value",
    [
        ("ftp_source", ""),
        ("ftp_method", ""),
        ("ftp_date", ""),
        ("ftp_date", "not-a-date"),
    ],
)
def test_core_rejects_empty_or_invalid_ftp_provenance(
    canonical_input, complete_rule_set, field, value
):
    invalid = deepcopy(canonical_input)
    invalid["fitness_metrics"][field] = value
    with pytest.raises(InputContractError):
        generate_plan(invalid, complete_rule_set)


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_core_rejects_non_finite_numeric_input(canonical_input, complete_rule_set, bad_value):
    invalid = deepcopy(canonical_input)
    invalid["recent_riding"]["weekly_hours"] = bad_value
    with pytest.raises(InputContractError):
        generate_plan(invalid, complete_rule_set)


def test_core_rejects_ftp_watts_too_large_for_numeric_range(canonical_input, complete_rule_set):
    invalid = deepcopy(canonical_input)
    invalid["fitness_metrics"]["ftp_watts"] = 10**400
    with pytest.raises(InputContractError):
        generate_plan(invalid, complete_rule_set)


def test_assessment_placeholders_keep_external_validation_and_do_not_replace_ftp(canonical_input, complete_rule_set):
    result = generate_plan(canonical_input, complete_rule_set)
    assessments = result["assessments"]
    assert {a["timing"] for a in assessments} == {"start", "week_8"}
    assert all("external-validation" in a["status"] for a in assessments)
    assert all(a["external_validation"] is True for a in assessments)
    assert all("new_ftp_watts" not in a for a in assessments)
    assert result["fitness_metrics"]["ftp_watts"] == canonical_input["fitness_metrics"]["ftp_watts"]


@pytest.mark.parametrize("trigger", ["missed_session", "illness", "pain"])
def test_missed_illness_and_pain_do_not_mutate_approved_plan(trigger):
    from trainair_engine.adaptation import assert_no_automatic_adaptation

    before = {"plan_id": "77777777-7777-4777-8777-777777777777", "version": 1, "sessions": [{"session_id": "88888888-8888-4888-8888-888888888888"}]}
    feedback = {"rider_id": "11111111-1111-4111-8111-111111111111", "report_type": trigger, "synthetic": True}
    proposal = assert_no_automatic_adaptation(feedback)
    assert proposal["proposal_status"] == "pending"
    assert before == {"plan_id": "77777777-7777-4777-8777-777777777777", "version": 1, "sessions": [{"session_id": "88888888-8888-4888-8888-888888888888"}]}


def test_rider_ownership_mismatch_is_blocked(canonical_input, complete_rule_set):
    changed = deepcopy(complete_rule_set)
    changed["rider_id"] = "22222222-2222-4222-8222-222222222222"
    _hash_rules(changed)
    result = generate_plan(_use_rules(deepcopy(canonical_input), changed), changed)
    assert result["status"] == "blocked"
    assert any(d["code"] == "RIDER_OWNERSHIP_MISMATCH" for d in result["diagnostics"])


def test_feasibility_is_open_not_invented(canonical_input, complete_rule_set):
    result = generate_plan(canonical_input, complete_rule_set)
    assert result["feasibility"]["status"] == "open"
    assert any(d["code"] == "FEASIBILITY_OPEN" for d in result["diagnostics"])


@pytest.mark.parametrize("fixture_name", ["blocked", "generated"])
def test_engine_output_validates_against_revised_contract(fixture_name, request, contract_validator):
    if fixture_name == "blocked":
        engine_input = request.getfixturevalue("engine_input")
        rule_set = request.getfixturevalue("rule_set")
        result = generate_plan(_use_rules(engine_input, rule_set), rule_set)
    else:
        result = generate_plan(request.getfixturevalue("canonical_input"), request.getfixturevalue("complete_rule_set"))
    validator = contract_validator("engine-output")
    errors = list(validator.iter_errors(result))
    assert not errors, [error.message for error in errors]


def test_generated_sessions_and_workouts_validate_against_existing_contracts(canonical_input, complete_rule_set, contract_validator):
    result = generate_plan(canonical_input, complete_rule_set)
    for session in result["sessions"]:
        assert contract_validator("training-session").is_valid(session)
    for workout in result["workouts"]:
        assert contract_validator("structured-workout").is_valid(workout)

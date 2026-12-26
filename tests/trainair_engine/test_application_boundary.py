import pytest

from copy import deepcopy
import json
from pathlib import Path

from trainair_engine.canonical import canonical_hash
from trainair_rules import load_rule_set

ROOT = Path(__file__).resolve().parents[2]


def test_rule_files_have_valid_canonical_hashes():
    for path in (ROOT / "docs/engine/rules").glob("*.json"):
        if path.name == "rule-set.schema.json":
            continue
        value = load_rule_set(path)
        assert value["content_hash"] == canonical_hash(value)
        assert value["content_hash"] != "sha256:" + "0" * 64


def test_rule_files_validate_against_rule_schema():
    from jsonschema import Draft202012Validator

    schema = json.loads((ROOT / "docs/engine/rules/rule-set.schema.json").read_text())
    validator = Draft202012Validator(schema)
    paths = [ROOT / "docs/engine/rules/raise-ftp-8w.draft.json"]
    paths += list((ROOT / "docs/engine/rules/test-fixtures").glob("*.json"))
    for path in paths:
        value = load_rule_set(path)
        assert not list(validator.iter_errors(value)), (path, [e.message for e in validator.iter_errors(value)])


def test_application_boundary_injects_contract_validators(canonical_input, complete_rule_set):
    from trainair_contracts import make_contract_validators, validator_callable
    from trainair_engine.engine import generate_plan

    validators = make_contract_validators()
    result = generate_plan(
        canonical_input,
        complete_rule_set,
        input_validator=validator_callable(validators["engine-input"]),
        rule_set_validator=validator_callable(validators["engine-rule-set"]),
        output_validator=validator_callable(validators["engine-output"]),
    )
    assert result["status"] == "generated"


def test_engine_input_contract_validation_is_enforced(canonical_input, complete_rule_set):
    from trainair_contracts import make_contract_validators, validator_callable
    from trainair_engine.engine import generate_plan
    from trainair_engine.models import InputContractError

    validators = make_contract_validators()
    invalid = deepcopy(canonical_input)
    invalid["fitness_metrics"]["critical_power_watts"] = 260
    with pytest.raises(InputContractError):
        generate_plan(
            invalid,
            complete_rule_set,
            input_validator=validator_callable(validators["engine-input"]),
            rule_set_validator=validator_callable(validators["engine-rule-set"]),
            output_validator=validator_callable(validators["engine-output"]),
        )


def test_resolved_rule_set_with_empty_open_points_passes_loader_and_facade(
    canonical_input, complete_rule_set, tmp_path
):
    from trainair_contracts import ValidatedEngine

    resolved = deepcopy(complete_rule_set)
    resolved["open_points"] = []
    resolved["content_hash"] = canonical_hash(resolved)
    path = tmp_path / "resolved-rule-set.json"
    path.write_text(json.dumps(resolved), encoding="utf-8")

    loaded = load_rule_set(path)
    engine_input = deepcopy(canonical_input)
    engine_input["rule_set_reference"] = {
        "rule_set_id": loaded["rule_set_id"],
        "version": loaded["version"],
        "content_hash": loaded["content_hash"],
    }
    result = ValidatedEngine().generate_plan(engine_input, loaded)
    assert result["status"] == "generated"
    assert result["rule_set_reference"]["content_hash"] == loaded["content_hash"]

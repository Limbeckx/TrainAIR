from copy import deepcopy
from pathlib import Path
import json

import pytest

from trainair_engine.rules import RuleSetError, validate_rule_set

ROOT = Path(__file__).resolve().parents[2]


def test_production_draft_fails_closed_with_unresolved_rules(rule_set):
    with pytest.raises(RuleSetError) as error:
        validate_rule_set(rule_set, require_complete=True)
    assert error.value.code == "UNRESOLVED_REQUIRED_RULE"


def test_invalid_rule_set_is_rejected(rule_set):
    invalid = deepcopy(rule_set)
    del invalid["rule_set_id"]
    with pytest.raises(RuleSetError, match="rule_set_id"):
        validate_rule_set(invalid, require_complete=True)


def test_content_hash_must_match_canonical_content(rule_set):
    from trainair_engine.canonical import canonical_hash

    rule_set["content_hash"] = canonical_hash(rule_set)
    validate_rule_set(rule_set, require_complete=False)
    rule_set["rules"]["prototype"]["duration_weeks"] = 12
    with pytest.raises(RuleSetError, match="content_hash"):
        validate_rule_set(rule_set, require_complete=False)


def test_complete_test_fixture_is_not_a_production_default(complete_rule_set):
    validate_rule_set(complete_rule_set, require_complete=True)
    assert complete_rule_set["validation_status"] == "test_only_complete"
    assert complete_rule_set["rules"]["prototype"]["required_numeric_rules"]["weekly_progression_percent"]["status"] == "test-only"


def test_rule_schema_validates_production_draft_and_test_fixture(complete_rule_set):
    from jsonschema import Draft202012Validator

    schema = json.loads((ROOT / "docs/engine/rules/rule-set.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    draft = json.loads((ROOT / "docs/engine/rules/raise-ftp-8w.draft.json").read_text())
    assert not list(validator.iter_errors(draft))
    assert not list(validator.iter_errors(complete_rule_set))


def test_rule_schema_rejects_null_and_missing_open_metadata():
    from jsonschema import Draft202012Validator

    schema = json.loads((ROOT / "docs/engine/rules/rule-set.schema.json").read_text())
    validator = Draft202012Validator(schema)
    draft = json.loads((ROOT / "docs/engine/rules/raise-ftp-8w.draft.json").read_text())
    invalid = deepcopy(draft)
    invalid["rules"]["prototype"]["required_numeric_rules"]["weekly_progression_percent"]["value"] = None
    assert not validator.is_valid(invalid)
    missing = deepcopy(draft)
    del missing["rules"]["prototype"]["required_numeric_rules"]["weekly_progression_percent"]["open_point"]
    assert not validator.is_valid(missing)


def test_overlapping_boundary_ranges_are_rejected(complete_rule_set):
    from trainair_engine.canonical import canonical_hash

    overlapping = deepcopy(complete_rule_set)
    overlapping["rules"]["prototype"]["boundary_policy"]["ranges"][2]["high"] = 0.92
    overlapping["content_hash"] = canonical_hash(overlapping)
    with pytest.raises(RuleSetError, match="overlap"):
        validate_rule_set(overlapping)


def test_resolved_rule_set_may_have_empty_open_points(complete_rule_set):
    from trainair_engine.canonical import canonical_hash

    resolved = deepcopy(complete_rule_set)
    resolved["open_points"] = []
    resolved["content_hash"] = canonical_hash(resolved)
    validate_rule_set(resolved, require_complete=True)


def test_draft_unresolved_rule_set_requires_open_points(rule_set):
    from trainair_engine.canonical import canonical_hash

    draft = deepcopy(rule_set)
    draft["open_points"] = []
    draft["content_hash"] = canonical_hash(draft)
    with pytest.raises(RuleSetError, match="open point"):
        validate_rule_set(draft)


@pytest.mark.parametrize(
    "mutation",
    ["fractional_duration", "zero_target_low"],
)
def test_rule_planner_fields_align_with_session_contract(complete_rule_set, mutation):
    from jsonschema import Draft202012Validator

    value = deepcopy(complete_rule_set)
    plan = value["rules"]["prototype"]["synthetic_plan"]
    if mutation == "fractional_duration":
        plan[0]["duration_minutes"] = 45.5
    else:
        plan[0]["target_power_range"]["low"] = 0
    from trainair_engine.canonical import canonical_hash

    value["content_hash"] = canonical_hash(value)
    schema = json.loads((ROOT / "docs/engine/rules/rule-set.schema.json").read_text())
    assert not Draft202012Validator(schema).is_valid(value)
    with pytest.raises(RuleSetError):
        validate_rule_set(value, require_complete=True)

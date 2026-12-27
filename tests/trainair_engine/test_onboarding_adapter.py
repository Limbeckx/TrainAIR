"""Integration tests for the confirmed-onboarding -> engine adapter.

All submissions and rule values are synthetic. The complete rule fixture is
explicitly test-only and is never treated as approved training guidance.
"""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from trainair_contracts import make_contract_validators
from trainair_engine import deterministic_id
from trainair_engine.canonical import canonical_hash
from trainair_onboarding import (
    OnboardingMappingError,
    map_confirmed_onboarding,
    run_onboarding_engine,
    run_synthetic_mechanics_proof,
)
from trainair_rules import load_rule_set

ROOT = Path(__file__).resolve().parents[2]
RIDER_A = "11111111-1111-4111-8111-111111111111"
RIDER_B = "22222222-2222-4222-8222-222222222222"
SUBMISSION_ID = "44444444-4444-4444-8444-444444444444"
PRODUCTION_DRAFT = ROOT / "docs/engine/rules/raise-ftp-8w.draft.json"
COMPLETE_FIXTURE = ROOT / "docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json"
SUBMISSION_FIXTURE = ROOT / "docs/engine/fixtures/onboarding-submission.confirmed.synthetic.json"


def base_submission() -> dict:
    return json.loads(SUBMISSION_FIXTURE.read_text(encoding="utf-8"))


def codes(diagnostics: list[dict]) -> list[str]:
    return [item["code"] for item in diagnostics]


@pytest.fixture(scope="module")
def validators():
    return make_contract_validators()


def test_maps_imported_values_deterministically_without_mutating_submission(validators):
    submission = base_submission()
    original = deepcopy(submission)
    mapping = map_confirmed_onboarding(submission, PRODUCTION_DRAFT)

    assert submission == original
    assert mapping.preserved_submission == original
    assert mapping.preserved_submission is not submission
    assert mapping.engine_input["rider_id"] == RIDER_A
    assert mapping.engine_input["onboarding_reference"] == {"submission_id": SUBMISSION_ID}
    assert mapping.engine_input["goal"]["goal_type"] == "raise_ftp"
    assert mapping.engine_input["goal"]["duration_weeks"] == 8
    assert mapping.engine_input["goal"]["created_at"] == submission["confirmed_at"]
    assert "event" not in mapping.engine_input["goal"]
    assert mapping.engine_input["recent_riding"] == {
        "rides_per_week": 3,
        "longest_ride_meters": 60000,
        "structured_experience": "Some structured rides",
    }
    assert mapping.engine_input["effort_capabilities"] == {
        "sensors": ["power"],
        "indoor_setup": True,
    }
    assert mapping.engine_input["fitness_metrics"] == {
        "ftp_watts": 250,
        "ftp_source": "Synthetic field test",
        "ftp_method": "20-minute test",
        "ftp_date": "2026-12-20",
        "heart_rate_bpm": 165,
        "weight_kilograms": 75,
        "terrain": "Road",
    }
    assert "availability" not in mapping.engine_input
    assert "safety_restrictions" not in mapping.engine_input
    assert "display_name" not in mapping.engine_input
    assert "email" not in mapping.engine_input
    assert "adult_confirmed" not in mapping.engine_input

    loaded = load_rule_set(PRODUCTION_DRAFT)
    assert mapping.engine_input["rule_set_reference"] == {
        "rule_set_id": loaded["rule_set_id"],
        "version": loaded["version"],
        "content_hash": loaded["content_hash"],
    }
    assert mapping.engine_input["engine_input_id"] == deterministic_id(
        "engine_input",
        RIDER_A,
        SUBMISSION_ID,
        loaded["rule_set_id"],
        loaded["content_hash"],
    )
    assert mapping.engine_input["goal"]["goal_id"] == deterministic_id("goal", RIDER_A, SUBMISSION_ID)
    assert not list(validators["engine-input"].iter_errors(mapping.engine_input))

    assert mapping.unmapped_fields == [
        "availability_minutes",
        "availability_notes",
        "display_name",
        "email",
        "long_ride_day",
        "max_sessions_per_week",
        "preference",
    ]
    assert {
        "PROFILE_FIELDS_UNMAPPED",
        "AVAILABILITY_UNMAPPED",
        "SAFETY_SCREENING_OPEN",
    } <= set(codes(mapping.mapping_diagnostics))
    availability_diag = next(item for item in mapping.mapping_diagnostics if item["code"] == "AVAILABILITY_UNMAPPED")
    assert availability_diag["status"] == "open"
    assert "recorded availability decisions do not yet have an approved weekly-to-dated scheduling implementation" in availability_diag["message"]

    repeated = map_confirmed_onboarding(deepcopy(original), PRODUCTION_DRAFT)
    assert repeated.engine_input == mapping.engine_input
    assert repeated.mapping_diagnostics == mapping.mapping_diagnostics
    assert repeated.unmapped_fields == mapping.unmapped_fields


def test_corrections_override_and_removals_delete_without_mutating_imported_values():
    submission = base_submission()
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "structured_experience": "Experienced with structured training",
        "sensors": ["power", "heart_rate"],
        "removed_fields": ["rides_per_week", "longest_ride_kilometers"],
    }
    original = deepcopy(submission)
    mapping = map_confirmed_onboarding(submission, PRODUCTION_DRAFT)

    assert mapping.engine_input["recent_riding"] == {
        "structured_experience": "Experienced with structured training",
    }
    assert mapping.engine_input["effort_capabilities"]["sensors"] == ["power", "heart_rate"]
    assert "rides_per_week" not in mapping.engine_input["recent_riding"]
    assert "longest_ride_meters" not in mapping.engine_input["recent_riding"]
    assert submission == original
    assert mapping.preserved_submission["imported_values"]["structured_experience"] == "Some structured rides"
    assert mapping.preserved_submission["imported_values"]["rides_per_week"] == 3


def test_removed_legacy_recent_riding_fields_are_not_accepted():
    submission = base_submission()
    submission["imported_values"].update({
        "weekly_hours": 5,
        "recent_break": "None",
        "other_training": "None",
    })
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    diagnostic = error.value.diagnostics[0]
    assert diagnostic["code"] == "REMOVED_ONBOARDING_FIELDS"
    assert "other_training" in diagnostic["message"]
    assert "recent_break" in diagnostic["message"]
    assert "weekly_hours" in diagnostic["message"]


def test_rejects_removal_correction_conflicts_and_invalid_removals():
    submission = base_submission()
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "structured_experience": "Experienced with structured training",
        "removed_fields": ["structured_experience"],
    }
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    assert "REMOVED_FIELD_ALSO_CORRECTED" in codes(error.value.diagnostics)
    assert "structured_experience" in str(error.value)

    unknown = base_submission()
    unknown["rider_corrections"] = {"adult_confirmed": True, "removed_fields": ["not_imported"]}
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(unknown, PRODUCTION_DRAFT)
    assert "REMOVED_FIELD_NOT_IMPORTED" in codes(error.value.diagnostics)


def test_cleared_ftp_group_maps_no_ftp_and_partial_removal_fails():
    cleared = base_submission()
    cleared["rider_corrections"] = {
        "adult_confirmed": True,
        "removed_fields": ["ftp_watts", "ftp_source", "ftp_method", "ftp_date"],
    }
    mapping = map_confirmed_onboarding(cleared, PRODUCTION_DRAFT)
    fitness = mapping.engine_input["fitness_metrics"]
    assert not set(fitness) & {"ftp_watts", "ftp_source", "ftp_method", "ftp_date"}
    assert "INCOMPLETE_FTP_PROVENANCE" not in codes(mapping.mapping_diagnostics)
    assert mapping.preserved_submission["imported_values"]["ftp_watts"] == 250

    partial = base_submission()
    partial["rider_corrections"] = {
        "adult_confirmed": True,
        "removed_fields": ["ftp_watts"],
    }
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(partial, PRODUCTION_DRAFT)
    assert "INCOMPLETE_FTP_PROVENANCE" in codes(error.value.diagnostics)

    missing_metadata = base_submission()
    missing_metadata["rider_corrections"] = {
        "adult_confirmed": True,
        "removed_fields": ["ftp_method"],
    }
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(missing_metadata, PRODUCTION_DRAFT)
    assert "INCOMPLETE_FTP_PROVENANCE" in codes(error.value.diagnostics)


@pytest.mark.parametrize(
    ("mutate", "expected_code"),
    [
        (lambda s: s.update(submission_status="submitted"), "SUBMISSION_NOT_CONFIRMED"),
        (lambda s: s.pop("confirmed_at"), "MISSING_CONFIRMED_AT"),
        (lambda s: s.update(confirmed_at="not-a-timestamp"), "INVALID_CONFIRMED_AT"),
        (lambda s: s.update(confirmed_at="2026-12-26T10:10:00+01:00"), "INVALID_CONFIRMED_AT"),
        (lambda s: s["rider_corrections"].update(adult_confirmed=False), "ADULT_CONFIRMATION_REQUIRED"),
        (lambda s: s["rider_corrections"].pop("adult_confirmed"), "ADULT_CONFIRMATION_REQUIRED"),
        (lambda s: s.pop("rider_id"), "ONBOARDING_SCHEMA_INVALID"),
    ],
)
def test_rejects_non_actionable_submissions(mutate, expected_code):
    submission = base_submission()
    mutate(submission)
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    assert expected_code in codes(error.value.diagnostics)


def test_rejects_rider_mismatch_against_rider_owned_rule_set(tmp_path):
    rule_set = json.loads(PRODUCTION_DRAFT.read_text(encoding="utf-8"))
    rule_set["rider_id"] = RIDER_B
    rule_set["content_hash"] = canonical_hash(rule_set)
    path = tmp_path / "other-rider.draft.json"
    path.write_text(json.dumps(rule_set), encoding="utf-8")

    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(base_submission(), path)
    assert "RIDER_ID_MISMATCH" in codes(error.value.diagnostics)


def test_critical_power_is_reported_unmapped_and_never_substituted_for_ftp():
    submission = base_submission()
    submission["imported_values"]["critical_power_watts"] = 260
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "removed_fields": ["ftp_watts", "ftp_source", "ftp_method", "ftp_date"],
    }
    result = run_onboarding_engine(submission, PRODUCTION_DRAFT)

    assert "critical_power_watts" in result.unmapped_fields
    assert "CRITICAL_POWER_NOT_SUBSTITUTED" in codes(result.mapping_diagnostics)
    assert "critical_power_watts" not in result.engine_output.get("fitness_metrics", {})
    assert "ftp_watts" not in result.engine_input["fitness_metrics"]
    assert result.engine_output["status"] == "blocked"
    assert "MISSING_FTP_METADATA" in codes(result.engine_output["diagnostics"])


def test_event_goal_maps_event_fields_converts_distance_and_omits_duration():
    submission = base_submission()
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "goal_type": "event",
        "event_date": "2027-06-15",
        "event_distance_kilometers": 100,
        "event_elevation_meters": 1200,
        "event_ambition": "Finish comfortably",
        "removed_fields": ["duration_weeks"],
    }
    mapping = map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    goal = mapping.engine_input["goal"]
    assert goal["goal_type"] == "event"
    assert "duration_weeks" not in goal
    assert goal["event"] == {
        "event_date": "2027-06-15",
        "distance_meters": 100000,
        "elevation_meters": 1200,
        "ambition": "Finish comfortably",
    }
    assert not list(make_contract_validators()["engine-input"].iter_errors(mapping.engine_input))

    result = run_onboarding_engine(submission, COMPLETE_FIXTURE)
    assert result.engine_output["status"] == "blocked"
    assert "UNSUPPORTED_PROTOTYPE_GOAL" in codes(result.engine_output["diagnostics"])
    assert result.engine_input["goal"] == goal


def test_event_goal_with_effective_duration_is_rejected():
    submission = base_submission()
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "goal_type": "event",
        "event_date": "2027-06-15",
        "event_distance_kilometers": 100,
        "event_elevation_meters": 1200,
    }
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    assert "EVENT_GOAL_HAS_DURATION" in codes(error.value.diagnostics)


@pytest.mark.parametrize(
    ("goal_type", "duration", "expected_code"),
    [
        ("get_fit", 12, "UNSUPPORTED_PROTOTYPE_GOAL"),
        ("ride_farther", 8, "UNSUPPORTED_PROTOTYPE_GOAL"),
        ("raise_ftp", 12, "UNSUPPORTED_PLAN_DURATION"),
    ],
)
def test_other_goals_and_durations_are_preserved_and_engine_blocks_unsupported(
    goal_type, duration, expected_code
):
    submission = base_submission()
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "goal_type": goal_type,
        "duration_weeks": duration,
    }
    result = run_onboarding_engine(submission, COMPLETE_FIXTURE)
    assert result.engine_input["goal"]["goal_type"] == goal_type
    assert result.engine_input["goal"]["duration_weeks"] == duration
    assert result.engine_output["status"] == "blocked"
    assert expected_code in codes(result.engine_output["diagnostics"])
    assert "plan_id" not in result.engine_output
    assert "sessions" not in result.engine_output
    assert "workouts" not in result.engine_output


def test_non_event_goal_with_event_fields_is_rejected():
    submission = base_submission()
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "event_date": "2027-06-15",
    }
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    assert "NON_EVENT_GOAL_HAS_EVENT_FIELDS" in codes(error.value.diagnostics)


def test_production_draft_blocks_without_plan_and_preserves_unresolved_diagnostics(validators):
    submission = base_submission()
    original = deepcopy(submission)
    result = run_onboarding_engine(submission, PRODUCTION_DRAFT)

    assert result.engine_input["goal"]["goal_type"] == "raise_ftp"
    assert result.engine_input["goal"]["duration_weeks"] == 8
    assert result.engine_output["status"] == "blocked"
    assert not set(result.engine_output) & {"plan_id", "plan_version", "sessions", "workouts"}
    assert result.actionable is False
    assert result.actionability_status == "blocked"
    assert result.actionable_output is None
    assert "UNRESOLVED_REQUIRED_RULE" in codes(result.actionability.blockers)
    assert {"AVAILABILITY_UNMAPPED", "SAFETY_SCREENING_OPEN"} <= set(codes(result.actionability.blockers))
    assert "UNRESOLVED_REQUIRED_RULE" in codes(result.engine_output["diagnostics"])
    assert "PRODUCTION_RULES_NOT_APPROVED" in codes(result.engine_output["diagnostics"])
    assert not list(validators["engine-output"].iter_errors(result.engine_output))
    assert "mapping_diagnostics" not in result.engine_input
    assert "mapping_diagnostics" not in result.engine_output
    assert not set(codes(result.engine_output["diagnostics"])) & {
        "AVAILABILITY_UNMAPPED",
        "SAFETY_SCREENING_OPEN",
        "PROFILE_FIELDS_UNMAPPED",
    }
    assert submission == original
    assert result.preserved_submission == original


def test_synthetic_test_only_complete_fixture_generates_schema_valid_deterministic_output(tmp_path):
    """Synthetic test-only fixture proof; values are not training guidance."""
    submission = base_submission()
    result = run_synthetic_mechanics_proof(submission, COMPLETE_FIXTURE)
    output = result.engine_output
    assert result.engine_input["goal"]["goal_type"] == "raise_ftp"
    assert result.engine_input["goal"]["duration_weeks"] == 8
    assert output["status"] == "generated"
    assert output["synthetic"] is True
    assert output["test_only"] is True
    assert output["rule_set_validation_status"] == "test_only_complete"
    assert output["sessions"] and output["workouts"]
    assert not list(make_contract_validators()["engine-output"].iter_errors(output))

    repeated = run_synthetic_mechanics_proof(deepcopy(submission), COMPLETE_FIXTURE)
    assert repeated.engine_input == result.engine_input
    assert repeated.engine_output == output

    submission_path = tmp_path / "submission.json"
    submission_path.write_text(json.dumps(submission), encoding="utf-8")
    script = (
        "import json, sys\n"
        "from trainair_onboarding import run_synthetic_mechanics_proof\n"
        "submission = json.load(open(sys.argv[1], encoding='utf-8'))\n"
        "result = run_synthetic_mechanics_proof(submission, sys.argv[2])\n"
        "print(json.dumps({'engine_input': result.engine_input, 'engine_output': result.engine_output}, sort_keys=True))\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    process = subprocess.run(
        [sys.executable, "-c", script, str(submission_path), str(COMPLETE_FIXTURE)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    fresh = json.loads(process.stdout)
    assert fresh["engine_input"] == result.engine_input
    assert fresh["engine_output"] == output


def test_rule_set_reference_comes_from_verified_loaded_file_and_tampering_is_rejected(tmp_path):
    rule_set = json.loads(PRODUCTION_DRAFT.read_text(encoding="utf-8"))
    rule_set["version"] = "0.1.0-synthetic-adapter-test"
    rule_set["content_hash"] = canonical_hash(rule_set)
    changed_path = tmp_path / "changed.draft.json"
    changed_path.write_text(json.dumps(rule_set), encoding="utf-8")

    mapping = map_confirmed_onboarding(base_submission(), changed_path)
    assert mapping.engine_input["rule_set_reference"] == {
        "rule_set_id": rule_set["rule_set_id"],
        "version": rule_set["version"],
        "content_hash": rule_set["content_hash"],
    }
    assert mapping.engine_input["rule_set_reference"]["content_hash"] != load_rule_set(PRODUCTION_DRAFT)["content_hash"]

    tampered = json.loads(PRODUCTION_DRAFT.read_text(encoding="utf-8"))
    tampered["version"] = "tampered"
    tampered_path = tmp_path / "tampered.draft.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    from trainair_rules import RuleSetError

    with pytest.raises(RuleSetError):
        map_confirmed_onboarding(base_submission(), tampered_path)


def test_engine_does_not_import_adapter_and_adapter_uses_public_boundaries():
    adapter_text = (ROOT / "src" / "trainair_onboarding.py").read_text(encoding="utf-8")
    assert "from trainair_contracts import ValidatedEngine" in adapter_text
    assert "from trainair_engine.engine import" not in adapter_text
    for path in (ROOT / "src" / "trainair_engine").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "trainair_onboarding" not in text
        assert "trainair_actionability" not in text
        assert "OnboardingFlow" not in text

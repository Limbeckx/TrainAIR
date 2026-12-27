"""Tests for the application-layer onboarding actionability safeguard.

The complete synthetic fixture is exercised only in explicitly named
synthetic/test-only mechanics-proof tests; its values are not training guidance.
"""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest

from trainair_actionability import (
    BLOCKING,
    FATAL_MAPPING_DIAGNOSTIC_CODES,
    MAPPING_DIAGNOSTIC_POLICY,
    NON_BLOCKING,
    REQUIRES_PRODUCT_DECISION,
    assess_actionability,
    classify_mapping_diagnostics,
    policy_for_diagnostic,
)
from trainair_contracts import make_contract_validators
from trainair_onboarding import (
    OnboardingMappingError,
    TestOnlyMechanicsError,
    map_confirmed_onboarding,
    run_onboarding_engine,
    run_synthetic_mechanics_proof,
)

ROOT = Path(__file__).resolve().parents[2]
PRODUCTION_DRAFT = ROOT / "docs/engine/rules/raise-ftp-8w.draft.json"
COMPLETE_FIXTURE = ROOT / "docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json"
SUBMISSION_FIXTURE = ROOT / "docs/engine/fixtures/onboarding-submission.confirmed.synthetic.json"


def base_submission() -> dict:
    return json.loads(SUBMISSION_FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def validators():
    return make_contract_validators()


def codes(items: list[dict]) -> list[str]:
    return [item["code"] for item in items]


def diagnostic(code: str, message: str = "synthetic diagnostic") -> dict:
    return {
        "code": code,
        "message": message,
        "status": "open",
        "source": "synthetic-source",
    }


def non_test_generated_output(**overrides) -> dict:
    value = {
        "status": "generated",
        "diagnostics": [],
        "synthetic": False,
        "test_only": False,
    }
    value.update(overrides)
    return value


def test_every_mapping_diagnostic_has_a_classification_and_unknown_fails_closed():
    expected_advisory = {
        "PROFILE_FIELDS_UNMAPPED",
        "AVAILABILITY_UNMAPPED",
        "SAFETY_SCREENING_OPEN",
        "CRITICAL_POWER_NOT_SUBSTITUTED",
        "UNMAPPED_ONBOARDING_FIELDS",
    }
    assert expected_advisory <= set(MAPPING_DIAGNOSTIC_POLICY)
    assert set(MAPPING_DIAGNOSTIC_POLICY) == set(FATAL_MAPPING_DIAGNOSTIC_CODES) | expected_advisory
    assert MAPPING_DIAGNOSTIC_POLICY["PROFILE_FIELDS_UNMAPPED"].classification == NON_BLOCKING
    assert MAPPING_DIAGNOSTIC_POLICY["PROFILE_FIELDS_UNMAPPED"].blocks_actionable is False
    assert MAPPING_DIAGNOSTIC_POLICY["AVAILABILITY_UNMAPPED"].classification == REQUIRES_PRODUCT_DECISION
    assert MAPPING_DIAGNOSTIC_POLICY["AVAILABILITY_UNMAPPED"].blocks_actionable is True
    assert MAPPING_DIAGNOSTIC_POLICY["SAFETY_SCREENING_OPEN"].classification == REQUIRES_PRODUCT_DECISION
    assert MAPPING_DIAGNOSTIC_POLICY["SAFETY_SCREENING_OPEN"].blocks_actionable is True
    assert MAPPING_DIAGNOSTIC_POLICY["UNMAPPED_ONBOARDING_FIELDS"].classification == BLOCKING
    assert MAPPING_DIAGNOSTIC_POLICY["UNMAPPED_ONBOARDING_FIELDS"].blocks_actionable is True
    assert MAPPING_DIAGNOSTIC_POLICY["CRITICAL_POWER_NOT_SUBSTITUTED"].classification == BLOCKING
    assert MAPPING_DIAGNOSTIC_POLICY["CRITICAL_POWER_NOT_SUBSTITUTED"].blocks_actionable is True

    unknown = policy_for_diagnostic("SOME_FUTURE_DIAGNOSTIC")
    assert unknown.classification == BLOCKING
    assert unknown.blocks_actionable is True
    assert "fails closed" in unknown.rationale.lower()

    mapping = map_confirmed_onboarding(base_submission(), PRODUCTION_DRAFT)
    rows = classify_mapping_diagnostics(mapping.mapping_diagnostics)
    assert {row["code"] for row in mapping.mapping_diagnostics} <= set(MAPPING_DIAGNOSTIC_POLICY)
    for row in rows:
        assert {"classification", "blocks_actionable", "rationale"} <= set(row)


@pytest.mark.parametrize(
    ("code", "classification"),
    [
        ("AVAILABILITY_UNMAPPED", REQUIRES_PRODUCT_DECISION),
        ("SAFETY_SCREENING_OPEN", REQUIRES_PRODUCT_DECISION),
        ("UNMAPPED_ONBOARDING_FIELDS", BLOCKING),
    ],
)
def test_open_availability_safety_and_unknown_field_diagnostics_block_actionability(code, classification):
    assessment = assess_actionability([diagnostic(code)], [], non_test_generated_output())
    assert assessment.actionable is False
    assert code in codes(assessment.blockers)
    blocker = next(item for item in assessment.blockers if item["code"] == code)
    assert blocker["classification"] == classification
    assert blocker["blocks_actionable"] is True
    assert blocker["rationale"]


def test_profile_unmapped_is_non_blocking_but_unclassified_or_open_engine_diagnostic_blocks():
    profile = assess_actionability(
        [diagnostic("PROFILE_FIELDS_UNMAPPED")],
        ["display_name", "email"],
        non_test_generated_output(),
    )
    assert profile.actionable is True
    assert profile.blockers == []
    assert profile.diagnostic_classifications[0]["classification"] == NON_BLOCKING

    unknown = assess_actionability(
        [diagnostic("SOME_FUTURE_DIAGNOSTIC")],
        [],
        non_test_generated_output(),
    )
    assert unknown.actionable is False
    assert "SOME_FUTURE_DIAGNOSTIC" in codes(unknown.blockers)

    feasibility = assess_actionability(
        [],
        [],
        non_test_generated_output(diagnostics=[{
            "code": "FEASIBILITY_OPEN",
            "message": "Feasibility thresholds are open.",
            "status": "open",
            "source": "engine-output.schema.json",
        }]),
    )
    assert feasibility.actionable is False
    assert "FEASIBILITY_OPEN" in codes(feasibility.blockers)


def test_application_endpoint_hides_test_only_generated_sessions_and_workouts(validators):
    result = run_onboarding_engine(base_submission(), COMPLETE_FIXTURE)
    assert result.actionable is False
    assert result.actionability_status == "blocked"
    assert result.engine_output is None
    assert result.actionable_output is None
    assert {"AVAILABILITY_UNMAPPED", "SAFETY_SCREENING_OPEN", "TEST_ONLY_OUTPUT"} <= set(
        codes(result.actionability.blockers)
    )
    assert result.mapping_diagnostics  # mapping diagnostics remain separate and available
    assert result.preserved_submission["rider_id"] == base_submission()["rider_id"]

    raw_mechanics = run_synthetic_mechanics_proof(base_submission(), COMPLETE_FIXTURE)
    assert raw_mechanics.engine_output["status"] == "generated"
    assert raw_mechanics.engine_output["sessions"]
    assert raw_mechanics.engine_output["workouts"]
    assert raw_mechanics.engine_output["test_only"] is True
    assert not list(validators["engine-output"].iter_errors(raw_mechanics.engine_output))


def test_unknown_field_diagnostic_blocks_actionable_output_and_preserves_submission():
    submission = base_submission()
    submission["imported_values"]["mystery_field"] = "synthetic-extra"
    result = run_onboarding_engine(submission, COMPLETE_FIXTURE)
    assert result.actionable is False
    assert result.actionability_status == "blocked"
    assert result.engine_output is None
    assert "UNMAPPED_ONBOARDING_FIELDS" in codes(result.actionability.blockers)
    assert "mystery_field" in result.unmapped_fields
    assert result.preserved_submission["imported_values"]["mystery_field"] == "synthetic-extra"


def test_production_draft_remains_blocked_and_safeguard_never_produces_actionable_plan(validators):
    result = run_onboarding_engine(base_submission(), PRODUCTION_DRAFT)
    assert result.actionable is False
    assert result.actionability_status == "blocked"
    assert result.actionable_output is None
    assert result.engine_output is not None
    assert result.engine_output["status"] == "blocked"
    assert not set(result.engine_output) & {"plan_id", "plan_version", "sessions", "workouts"}
    assert {"UNRESOLVED_REQUIRED_RULE", "PRODUCTION_RULES_NOT_APPROVED"} <= set(
        codes(result.actionability.blockers)
    )
    assert {"AVAILABILITY_UNMAPPED", "SAFETY_SCREENING_OPEN"} <= set(
        codes(result.actionability.blockers)
    )
    assert not list(validators["engine-output"].iter_errors(result.engine_output))


def test_synthetic_mechanics_proof_refuses_non_test_fixtures():
    with pytest.raises(TestOnlyMechanicsError):
        run_synthetic_mechanics_proof(base_submission(), PRODUCTION_DRAFT)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("weekly_hours", float("nan")),
        ("weight_kilograms", float("inf")),
        ("ftp_watts", float("-inf")),
    ],
)
def test_mapping_rejects_non_finite_direct_numeric_fields(field, value):
    submission = base_submission()
    submission["imported_values"][field] = value
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    assert "INVALID_MAPPED_NUMBER" in codes(error.value.diagnostics)


def test_mapping_rejects_non_finite_event_elevation():
    submission = base_submission()
    submission["rider_corrections"] = {
        "adult_confirmed": True,
        "goal_type": "event",
        "event_date": "2027-06-15",
        "event_distance_kilometers": 100,
        "event_elevation_meters": float("nan"),
        "removed_fields": ["duration_weeks"],
    }
    with pytest.raises(OnboardingMappingError) as error:
        map_confirmed_onboarding(submission, PRODUCTION_DRAFT)
    assert "INVALID_MAPPED_NUMBER" in codes(error.value.diagnostics)


def test_safeguard_does_not_mutate_contracted_engine_objects():
    mapping = map_confirmed_onboarding(base_submission(), PRODUCTION_DRAFT)
    result = run_onboarding_engine(base_submission(), PRODUCTION_DRAFT)
    contract_keys = set(make_contract_validators()["engine-input"].schema["properties"])
    output_keys = set(make_contract_validators()["engine-output"].schema["properties"])
    assert set(mapping.engine_input) <= contract_keys
    assert set(result.engine_output) <= output_keys
    assert "actionability" not in result.engine_input
    assert "actionability" not in result.engine_output
    assert "blockers" not in result.engine_output

"""Shared synthetic fixtures and schema validators for engine tests.

All identifiers and values in this file are synthetic. Numeric values marked
``test-only`` exist only to exercise planner mechanics and are not approved
training guidance.
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from trainair_engine.canonical import canonical_hash

ROOT = Path(__file__).resolve().parents[2]
RIDER_A = "11111111-1111-4111-8111-111111111111"
RIDER_B = "22222222-2222-4222-8222-222222222222"
RULE_ID = "ffffffff-ffff-4fff-8fff-ffffffffffff"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _open_rule(name: str) -> dict:
    return {
        "status": "open",
        "source": "ENG-D11",
        "external_validation": True,
        "open_point": f"No reviewed value is available for {name}.",
    }


def _test_rule(**values) -> dict:
    return {
        "status": "test-only",
        "source": "SYNTHETIC-FIXTURE",
        "external_validation": False,
        "open_point": "Synthetic fixture only; not approved training guidance.",
        **values,
    }


@pytest.fixture
def engine_input():
    return {
        "rider_id": RIDER_A,
        "engine_input_id": "55555555-5555-4555-8555-555555555555",
        "onboarding_reference": {"submission_id": "44444444-4444-4444-8444-444444444444"},
        "goal": {
            "rider_id": RIDER_A,
            "goal_id": "33333333-3333-4333-8333-333333333334",
            "goal_type": "raise_ftp",
            "duration_weeks": 8,
            "created_at": "2026-12-26T10:00:00Z",
        },
        "recent_riding": {
            "rides_per_week": 3,
            "structured_experience": "Some structured rides",
        },
        "availability": [{"date": "2027-01-04", "duration_minutes": 60}],
        "effort_capabilities": {"sensors": ["power"]},
        "fitness_metrics": {
            "ftp_watts": 250,
            "ftp_source": "synthetic_field_test",
            "ftp_method": "synthetic_method",
            "ftp_date": "2027-01-01",
        },
        "safety_restrictions": {"screening_status": "synthetic_pending"},
        "rule_set_reference": {
            "rule_set_id": RULE_ID,
            "version": "0.1.0-test",
            "content_hash": "sha256:" + "a" * 64,
        },
    }


@pytest.fixture
def rule_set():
    value = {
        "rider_id": RIDER_A,
        "rule_set_id": RULE_ID,
        "version": "0.1.0-test",
        "format": "json",
        "content_hash": "sha256:" + "0" * 64,
        "validation_status": "draft_unresolved",
        "ownership_type": "rider",
        "synthetic": True,
        "rules": {
            "prototype": {
                "status": "open",
                "source": "ENG-D02",
                "goal_type": "raise_ftp",
                "duration_weeks": 8,
                "activation": "blocked",
                "zone_model": "coggan",
                "zone_model_version": "synthetic-v2",
                "boundary_policy": {
                    "id": "synthetic-display-ranges-v1",
                    "status": "test-only",
                    "source": "SYNTHETIC-FIXTURE",
                    "gap_policy": "reject",
                    "overlap_policy": "reject",
                    "ranges": [
                        {"zone": 1, "label": "active recovery", "low": 0, "high": 0.55},
                        {"zone": 2, "label": "endurance", "low": 0.56, "high": 0.75},
                        {"zone": 3, "label": "tempo", "low": 0.76, "high": 0.90},
                        {"zone": 4, "label": "lactate threshold", "low": 0.91, "high": 1.05},
                        {"zone": 5, "label": "VO2 max", "low": 1.06, "high": 1.20},
                        {"zone": 6, "label": "anaerobic capacity", "low": 1.21, "high": 1.50},
                        {"zone": 7, "label": "neuromuscular power", "low": 1.51}
                    ],
                },
                "required_numeric_rules": {
                    "weekly_progression_percent": _open_rule("weekly progression"),
                    "recovery_week": _open_rule("recovery week"),
                    "interval_dose": _open_rule("interval dose"),
                    "session_duration_minutes": _open_rule("session duration"),
                    "long_ride_progression": _open_rule("long-ride progression"),
                },
                "session_families": [
                    {"family": "recovery", "variants": [], "status": "confirmed-with-open-detail", "source": "ENG-D04"},
                    {"family": "endurance", "variants": [], "status": "confirmed-with-open-detail", "source": "ENG-D04"},
                    {"family": "threshold_development", "variants": ["sweet_spot", "threshold"], "status": "confirmed-with-open-detail", "source": "ENG-D04"},
                    {"family": "vo2_max", "variants": [], "status": "confirmed-with-open-detail", "source": "ENG-D04"},
                    {"family": "long_endurance", "variants": [], "status": "confirmed-with-open-detail", "source": "ENG-D04"},
                ],
                "assessments": [
                    {"timing": "start", "status": "confirmed-with-open-detail+external-validation", "source": "ENG-D05"},
                    {"timing": "week_8", "status": "confirmed-with-open-detail+external-validation", "source": "ENG-D05"},
                ],
            }
        },
        "open_points": ["Unresolved numeric rules must block production generation."],
    }
    value["content_hash"] = canonical_hash(value)
    return value


@pytest.fixture
def complete_rule_set(rule_set):
    """Return a complete, explicitly test-only fixture for planner mechanics."""
    value = deepcopy(rule_set)
    value["validation_status"] = "test_only_complete"
    prototype = value["rules"]["prototype"]
    prototype["activation"] = "test_only"
    prototype["required_numeric_rules"] = {
        "weekly_progression_percent": _test_rule(value=5),
        "recovery_week": _test_rule(value=4, week=4, volume_reduction_percent=50),
        "interval_dose": _test_rule(value=2, repeats=2, work_seconds=180, rest_seconds=180),
        "session_duration_minutes": _test_rule(value=45),
        "long_ride_progression": _test_rule(value=1000, weekly_distance_increase_meters=1000),
    }
    prototype["target_power_ranges"] = {
        "endurance": {"low": 0.56, "high": 0.75},
        "threshold_development": {
            "sweet_spot": {"low": 0.88, "high": 0.94},
            "threshold": {"low": 0.96, "high": 1.05},
        },
        "vo2_max": {"low": 1.06, "high": 1.20},
    }
    new = "New to structured training"
    some = "Some structured rides"
    experienced = "Experienced with structured training"
    prototype["synthetic_plan"] = [
        {"week": 1, "date": "2027-01-04", "family": "endurance", "duration_minutes": 45, "target_power_range": {"low": 0.56, "high": 0.75}, "experience_levels": [new, some, experienced]},
        {"week": 1, "date": "2027-01-06", "family": "endurance", "duration_minutes": 45, "target_power_range": {"low": 0.56, "high": 0.75}, "experience_levels": [new]},
        {"week": 1, "date": "2027-01-06", "family": "threshold_development", "variant": "sweet_spot", "duration_minutes": 45, "target_power_range": {"low": 0.88, "high": 0.94}, "experience_levels": [some, experienced]},
        {"week": 1, "date": "2027-01-07", "family": "threshold_development", "variant": "threshold", "duration_minutes": 45, "target_power_range": {"low": 0.96, "high": 1.05}, "experience_levels": [experienced]},
        {"week": 1, "date": "2027-01-08", "family": "vo2_max", "duration_minutes": 45, "target_power_range": {"low": 1.06, "high": 1.20}, "experience_levels": [some, experienced]},
        {"week": 1, "date": "2027-01-10", "family": "long_endurance", "duration_minutes": 45, "target_power_range": {"low": 0.56, "high": 0.75}, "experience_levels": [new, some, experienced]},
    ]
    value["version"] = "0.2.0-test"
    value["content_hash"] = canonical_hash(value)
    return value


@pytest.fixture
def canonical_input(engine_input, complete_rule_set):
    value = deepcopy(engine_input)
    value["rule_set_reference"] = {
        "rule_set_id": complete_rule_set["rule_set_id"],
        "version": complete_rule_set["version"],
        "content_hash": complete_rule_set["content_hash"],
    }
    return value


@pytest.fixture(scope="session")
def contract_validator():
    """Return a callable that validates one contract with local $ref resolution."""
    contracts = [
        "goal", "engine-input", "engine-output", "engine-rule-set",
        "training-session", "structured-workout", "rider-feedback", "plan-change-proposal",
    ]
    resources = []
    schemas = {}
    for name in contracts:
        schema = load(ROOT / "docs" / "contracts" / f"{name}.schema.json")
        schemas[name] = schema
        resources.append((schema["$id"], Resource.from_contents(schema)))
    registry = Registry().with_resources(resources)
    validators = {
        name: Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
        for name, schema in schemas.items()
    }
    return lambda name: validators[name]

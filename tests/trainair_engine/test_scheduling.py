"""Application scheduling boundary tests using synthetic data only."""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from trainair_contracts import make_contract_validators
from trainair_engine.canonical import canonical_hash
from trainair_scheduling import (
    SchedulingValidationError,
    SyntheticSchedulingError,
    run_synthetic_scheduling_mechanics,
    schedule_planning_request,
    validate_scheduling_result,
)

ROOT = Path(__file__).resolve().parents[2]
PLAN_EXAMPLE = ROOT / "docs/contracts/examples/planning-request.synthetic-example.json"
PENDING_EXAMPLE = ROOT / "docs/contracts/examples/scheduling-result.synthetic-example.json"
READY_EXAMPLE = ROOT / "docs/contracts/examples/scheduling-result.ready-for-engine.synthetic-example.json"
SUBMISSION_FIXTURE = ROOT / "docs/engine/fixtures/onboarding-submission.confirmed.synthetic.json"
COMPLETE_FIXTURE = ROOT / "docs/engine/rules/test-fixtures/raise-ftp-8w.complete.test-only.json"
DRAFT_FIXTURE = ROOT / "docs/engine/rules/raise-ftp-8w.draft.json"
SELECTION_TIME = "2026-12-28T10:00:00Z"
CONFIRM_TIME = "2026-12-28T10:05:00Z"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def plan_request(**changes) -> dict:
    value = load(PLAN_EXAMPLE)
    for path, replacement in changes.items():
        target = value
        parts = path.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = replacement
    return value


def complete_rule_set(**changes) -> dict:
    value = load(COMPLETE_FIXTURE)
    for path, replacement in changes.items():
        target = value
        parts = path.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = replacement
    value["content_hash"] = canonical_hash(value)
    return value


def selection_decisions(result: dict, *, target_weekday: str | None = None) -> list[dict]:
    grouped: dict[str, list[dict]] = {}
    for alternative in result["placement_alternatives"]:
        grouped.setdefault(alternative["session_key"], []).append(alternative)
    decisions = []
    preferred_session = min(grouped) if target_weekday is not None else None
    for conflict in result["conflicts"]:
        if conflict["kind"] != "soft_conflict":
            continue
        choices = grouped[conflict["planned_session_key"]]
        chosen = choices[0]
        if conflict["planned_session_key"] == preferred_session:
            preferred = [item for item in choices if item["weekday"] == target_weekday]
            if preferred:
                chosen = preferred[0]
        else:
            compliant = [item for item in choices if not item["requires_explicit_rider_confirmation"]]
            if compliant:
                chosen = compliant[0]
        decisions.append({
            "conflict_id": conflict["conflict_id"],
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": SELECTION_TIME,
            "selected_alternative_id": chosen["alternative_id"],
        })
    return decisions


def confirmation_decisions(result: dict, *, timestamp: str = CONFIRM_TIME) -> list[dict]:
    decisions = []
    for conflict in result["conflicts"]:
        if conflict["requires_explicit_rider_confirmation"] and not conflict["requires_alternative_selection"]:
            decisions.append({
                "conflict_id": conflict["conflict_id"],
                "status": "confirmed",
                "explicit_rider_confirmation": True,
                "confirmed_at": timestamp,
            })
    return decisions


def test_active_planning_request_requires_explicit_reconfirmation_and_rejects_notes():
    plan = plan_request()
    assert plan["contract_version"] == "0.4.0"
    assert "time_zone" not in plan
    assert plan["structured_experience"] == "Some structured rides"
    assert set(plan["soft_preferences"]["weekday_targets"]) == {
        "mon", "tue", "wed", "thu", "fri", "sat", "sun"
    }
    old_version = plan_request(contract_version="0.3.0")
    old_version["time_zone"] = {"iana_id": "Europe/Amsterdam", "rider_confirmed": True}
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(old_version, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] == "PLANNING_REQUEST_SCHEMA_INVALID"
    legacy_timezone = plan_request()
    legacy_timezone["time_zone"] = {"iana_id": "Europe/Amsterdam", "rider_confirmed": True}
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(legacy_timezone, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] == "PLANNING_REQUEST_SCHEMA_INVALID"
    missing_experience = plan_request()
    missing_experience.pop("structured_experience")
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(missing_experience, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] == "PLANNING_REQUEST_SCHEMA_INVALID"
    old_submission = load(SUBMISSION_FIXTURE)
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(old_submission, old_submission, load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] == "PLANNING_REQUEST_SCHEMA_INVALID"
    no_confirm = plan_request(confirmed_by_rider=False)
    with pytest.raises(SchedulingValidationError):
        run_synthetic_scheduling_mechanics(no_confirm, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    with_notes = plan_request(availability_notes="synthetic private note")
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(with_notes, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] == "PLANNING_REQUEST_SCHEMA_INVALID"


def test_source_submission_is_explicit_matched_and_not_mutated():
    plan = plan_request()
    submission = load(SUBMISSION_FIXTURE)
    original_submission = deepcopy(submission)
    original_plan = deepcopy(plan)
    result = run_synthetic_scheduling_mechanics(plan, submission, load(COMPLETE_FIXTURE), {"confirmations": []})
    assert plan == original_plan
    assert submission == original_submission
    assert result["source_submission_id"] == submission["submission_id"]

    mismatch = deepcopy(submission)
    mismatch["submission_id"] = "12345678-1234-4123-8123-123456789012"
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(plan, mismatch, load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] == "SOURCE_SUBMISSION_MISMATCH"

    draft_submission = deepcopy(submission)
    draft_submission["submission_status"] = "draft"
    draft_submission.pop("confirmed_at")
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(plan, draft_submission, load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] in {"SOURCE_SUBMISSION_NOT_CONFIRMED", "SOURCE_SUBMISSION_SCHEMA_INVALID"}


def test_date_range_and_non_finite_application_validation():
    plan = plan_request()

    reversed_range = deepcopy(plan)
    reversed_range["hard_constraints"]["blocked_dates"] = [
        {"start_date": "2027-02-19", "end_date": "2027-02-15"}
    ]
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(reversed_range, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] == "BLOCKED_DATE_RANGE_INVALID"

    invalid_date = deepcopy(plan)
    invalid_date["plan_start_date"] = "2027-02-30"
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(invalid_date, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    assert error.value.diagnostics[0]["code"] in {"PLANNING_REQUEST_SCHEMA_INVALID", "INVALID_DATE"}

    nonfinite = deepcopy(plan)
    nonfinite["soft_preferences"]["weekday_targets"]["mon"] = float("nan")
    with pytest.raises(SchedulingValidationError) as error:
        run_synthetic_scheduling_mechanics(nonfinite, load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []})
    assert any(item["code"] == "NON_FINITE_NUMBER" for item in error.value.diagnostics)


def test_duration_fail_closed_missing_unapproved_unresolved_nonpositive_and_nonfinite():
    plan = plan_request()
    submission = load(SUBMISSION_FIXTURE)

    for label, rule in (
        ("missing-value", complete_rule_set(**{"rules.prototype.required_numeric_rules.session_duration_minutes.value": None})),
        ("zero", complete_rule_set(**{"rules.prototype.required_numeric_rules.session_duration_minutes.value": 0})),
        ("negative", complete_rule_set(**{"rules.prototype.required_numeric_rules.session_duration_minutes.value": -10})),
        ("open-status", complete_rule_set(**{"rules.prototype.required_numeric_rules.session_duration_minutes.status": "open"})),
    ):
        if label == "missing-value":
            rule = load(COMPLETE_FIXTURE)
            del rule["rules"]["prototype"]["required_numeric_rules"]["session_duration_minutes"]["value"]
            rule["content_hash"] = canonical_hash(rule)
        result = run_synthetic_scheduling_mechanics(plan, submission, rule, {"confirmations": []})
        assert result["status"] == "blocked", label
        assert result["planned_slots"] == [] and result["placement_alternatives"] == []
        assert not {"plan_id", "sessions", "workouts"} & set(result)
        conflict = result["conflicts"][0]
        assert conflict["kind"] == "planned_session_duration_unavailable"
        assert conflict["blocks_scheduling"] is True
        assert conflict["rider_action"] == "resolve_blocking_condition"
        validate_scheduling_result(result, planning_request=plan, preserved_submission=submission, rule_set=rule, rider_decisions={"confirmations": []})

    nan_rule = load(COMPLETE_FIXTURE)
    nan_rule["rules"]["prototype"]["required_numeric_rules"]["session_duration_minutes"]["value"] = float("nan")
    nan_result = run_synthetic_scheduling_mechanics(plan, submission, nan_rule, {"confirmations": []})
    assert nan_result["status"] == "blocked"
    assert nan_result["conflicts"][0]["reason_code"] == "DURATION_VALUE_NON_FINITE"
    assert nan_result["planned_slots"] == [] and nan_result["placement_alternatives"] == []

    draft_result = schedule_planning_request(plan, submission, load(DRAFT_FIXTURE), {"confirmations": []})
    assert draft_result["status"] == "blocked"
    assert draft_result["conflicts"][0]["kind"] == "planned_session_duration_unavailable"
    assert draft_result["conflicts"][0]["reason_code"] == "DURATION_RULE_NOT_APPROVED"
    assert draft_result["planned_slots"] == [] and draft_result["placement_alternatives"] == []

    runtime_complete = schedule_planning_request(plan, submission, load(COMPLETE_FIXTURE), {"confirmations": []})
    assert runtime_complete["status"] == "blocked"
    assert runtime_complete["conflicts"][0]["reason_code"] == "DURATION_RULE_NOT_APPROVED_FOR_RUNTIME"
    assert runtime_complete["synthetic"] is True and runtime_complete["test_only"] is True
    assert runtime_complete["planned_slots"] == [] and runtime_complete["placement_alternatives"] == []


def test_hard_constraints_blocked_dates_long_ride_equipment_and_assessment_cap():
    plan = plan_request()
    submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)

    blocked_week = deepcopy(plan)
    blocked_week["hard_constraints"]["blocked_dates"] = [
        {"start_date": "2027-01-04", "end_date": "2027-01-10"}
    ]
    result = run_synthetic_scheduling_mechanics(blocked_week, submission, complete, {"confirmations": []})
    assert result["status"] == "blocked"
    assert any(item["reason_code"] in {"BLOCKED_DATE_NO_PLACEMENT", "LONG_RIDE_DAY_BLOCKED"} for item in result["conflicts"])
    assert result["planned_slots"] == [] and result["placement_alternatives"] == []

    blocked_long = deepcopy(plan)
    blocked_long["hard_constraints"]["blocked_dates"] = [
        {"start_date": "2027-01-09", "end_date": "2027-01-09"}
    ]
    result = run_synthetic_scheduling_mechanics(blocked_long, submission, complete, {"confirmations": []})
    assert result["status"] == "blocked"
    assert any(item["reason_code"] == "LONG_RIDE_DAY_BLOCKED" for item in result["conflicts"])
    assert result["planned_slots"] == [] and result["placement_alternatives"] == []

    indoor_without_setup = deepcopy(plan)
    indoor_without_setup["hard_constraints"]["equipment_capabilities"]["indoor_setup"] = False
    indoor_without_setup["soft_preferences"]["indoor_outdoor_preference"] = "indoor"
    result = run_synthetic_scheduling_mechanics(indoor_without_setup, submission, complete, {"confirmations": []})
    assert result["status"] == "blocked"
    assert any(item["reason_code"] == "INDOOR_EQUIPMENT_UNAVAILABLE" for item in result["conflicts"])
    assert result["planned_slots"] == [] and result["placement_alternatives"] == []

    outdoor_without_setup = deepcopy(plan)
    outdoor_without_setup["hard_constraints"]["equipment_capabilities"]["indoor_setup"] = False
    result = run_synthetic_scheduling_mechanics(outdoor_without_setup, submission, complete, {"confirmations": []})
    assert result["status"] == "confirmation_required"

    cap_four = plan_request(**{"hard_constraints.max_sessions_per_week": 4})
    result = run_synthetic_scheduling_mechanics(cap_four, submission, complete, {"confirmations": []})
    assert result["status"] == "blocked"
    cap_conflicts = [item for item in result["conflicts"] if item["reason_code"] == "SESSION_CAP_EXCEEDED"]
    assert cap_conflicts and "assessment placeholder" in cap_conflicts[0]["message"]
    assert result["planned_slots"] == [] and result["placement_alternatives"] == []

    cap_five = run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": []})
    assert cap_five["status"] == "confirmation_required"
    assert not any(item["reason_code"] == "SESSION_CAP_EXCEEDED" for item in cap_five["conflicts"])

    missing_week8 = load(COMPLETE_FIXTURE)
    missing_week8["rules"]["prototype"]["assessments"] = [
        item for item in missing_week8["rules"]["prototype"]["assessments"] if item["timing"] != "week_8"
    ]
    missing_week8["content_hash"] = canonical_hash(missing_week8)
    result = run_synthetic_scheduling_mechanics(plan, submission, missing_week8, {"confirmations": []})
    assert result["status"] == "blocked"
    assert result["conflicts"][0]["kind"] == "assessment_placeholder_unavailable"
    assert result["conflicts"][0]["blocks_scheduling"] is True
    assert result["planned_slots"] == [] and result["placement_alternatives"] == []
    assert "sessions" not in result and "workouts" not in result and "plan_id" not in result


def test_multi_week_conflicts_have_distinct_conflict_ids_and_return_blocked():
    plan = plan_request(**{"hard_constraints.max_sessions_per_week": 3})
    submission = load(SUBMISSION_FIXTURE)
    base = load(COMPLETE_FIXTURE)
    spec = base["rules"]["prototype"]["synthetic_plan"][0]
    families = ["endurance", "threshold_development", "vo2_max", "long_endurance"]
    sessions = []
    for week in (1, 2):
        for family in families:
            item = deepcopy(spec)
            item["week"] = week
            item["family"] = family
            item["date"] = f"2027-01-{4 + 7 * (week - 1):02d}"
            sessions.append(item)
    cap_rule = deepcopy(base)
    cap_rule["rules"]["prototype"]["synthetic_plan"] = sessions
    cap_rule["content_hash"] = canonical_hash(cap_rule)
    cap_result = run_synthetic_scheduling_mechanics(plan, submission, cap_rule, {"confirmations": []})
    assert cap_result["status"] == "blocked"
    cap_conflicts = [item for item in cap_result["conflicts"] if item["reason_code"] == "SESSION_CAP_EXCEEDED"]
    assert len(cap_conflicts) == 2
    assert {item["week"] for item in cap_conflicts} == {1, 2}
    assert len({item["conflict_id"] for item in cap_conflicts}) == 2

    long_sessions = []
    for week in (1, 2):
        for index in range(2):
            item = deepcopy(spec)
            item["week"] = week
            item["family"] = "long_endurance"
            item["date"] = f"2027-01-{4 + 7 * (week - 1) + index:02d}"
            long_sessions.append(item)
    long_rule = deepcopy(base)
    long_rule["rules"]["prototype"]["synthetic_plan"] = long_sessions
    long_rule["content_hash"] = canonical_hash(long_rule)
    long_plan = plan_request(**{"hard_constraints.max_sessions_per_week": 5})
    long_result = run_synthetic_scheduling_mechanics(long_plan, submission, long_rule, {"confirmations": []})
    assert long_result["status"] == "blocked"
    long_conflicts = [item for item in long_result["conflicts"] if item["reason_code"] == "LONG_RIDE_DAY_CONFLICT"]
    assert len(long_conflicts) == 2
    assert {item["week"] for item in long_conflicts} == {1, 2}
    assert len({item["conflict_id"] for item in long_conflicts}) == 2


def test_huge_integer_duration_fails_closed_without_overflow():
    rule = load(COMPLETE_FIXTURE)
    huge = 10**400
    rule["rules"]["prototype"]["required_numeric_rules"]["session_duration_minutes"]["value"] = huge
    for spec in rule["rules"]["prototype"]["synthetic_plan"]:
        spec["duration_minutes"] = huge
    rule["content_hash"] = canonical_hash(rule)
    result = run_synthetic_scheduling_mechanics(plan_request(), load(SUBMISSION_FIXTURE), rule, {"confirmations": []})
    assert result["status"] == "blocked"
    assert result["conflicts"][0]["kind"] == "planned_session_duration_unavailable"
    assert result["conflicts"][0]["reason_code"] == "DURATION_VALUE_INVALID"
    assert result["conflicts"][0]["blocks_scheduling"] is True
    assert result["planned_slots"] == [] and result["placement_alternatives"] == []


def test_long_ride_day_and_weekday_target_alternatives_without_silent_selection():
    result = run_synthetic_scheduling_mechanics(
        plan_request(), load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []}
    )
    assert result["status"] == "confirmation_required"
    assert result["planned_slots"] == []
    assert result["synthetic"] is True and result["test_only"] is True
    assert all(item["kind"] == "soft_conflict" for item in result["conflicts"])
    assert {item["reason_code"] for item in result["conflicts"]} == {"MULTIPLE_SOFT_PLACEMENT_ALTERNATIVES"}
    assert all(item["rider_action"] == "select_alternative" for item in result["conflicts"])
    assert all(item["requires_alternative_selection"] for item in result["conflicts"])

    grouped: dict[str, list[dict]] = {}
    for alternative in result["placement_alternatives"]:
        grouped.setdefault(alternative["session_key"], []).append(alternative)
        assert "rank" not in alternative and "score" not in alternative
    assert len(grouped) == 4
    assert sum(1 for items in grouped.values() if len(items) == 1) == 1
    long_options = next(items for items in grouped.values() if len(items) == 1)
    assert long_options[0]["weekday"] == "sat"
    for items in grouped.values():
        if len(items) > 1:
            assert all(item["weekday"] != "sat" for item in items)
    for items in grouped.values():
        dates = [item["scheduled_date"] for item in items]
        assert dates == sorted(dates)
    assert all(item["scheduled_date"].startswith("2027-01-") for item in result["placement_alternatives"])
    assert all(alt["duration_source"]["duration_rule"] == "session_duration_minutes" for alt in result["placement_alternatives"])
    assert all(alt["duration_source"]["approval_status"] == "test-only" for alt in result["placement_alternatives"])
    assert result["confirmations"] and all(item["status"] == "pending" for item in result["confirmations"])


def test_explicit_rider_confirmations_and_runtime_ready_gate():
    plan = plan_request(**{"soft_preferences.weekday_targets.mon": 30})
    submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)
    initial = run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": []})
    selected = {"confirmations": selection_decisions(initial, target_weekday="mon")}
    after_select = run_synthetic_scheduling_mechanics(plan, submission, complete, selected)
    assert after_select["status"] == "confirmation_required"
    assert after_select["planned_slots"] == []
    pending_outside = [
        item for item in after_select["confirmations"] if item["status"] == "pending"
    ]
    assert pending_outside
    resolved = {"confirmations": selected["confirmations"] + confirmation_decisions(after_select)}
    final = run_synthetic_scheduling_mechanics(plan, submission, complete, resolved)
    assert final["status"] == "blocked"
    assert final["conflicts"][0]["kind"] == "resolved_slot_engine_contract_unavailable"
    assert final["conflicts"][0]["blocks_scheduling"] is True
    assert final["planned_slots"] == []
    assert final["placement_alternatives"]
    assert final["confirmations"] and all(item["status"] == "confirmed" for item in final["confirmations"])
    assert final["status"] != "ready_for_engine"
    assert not {"plan_id", "sessions", "workouts"} & set(final)
    mixed_blocked = deepcopy(final)
    mixed_blocked["conflicts"].append({
        "conflict_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        "kind": "hard_constraint",
        "blocks_scheduling": True,
        "rider_action": "adjust_schedule",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "SYNTHETIC_HARD_BLOCK",
        "message": "Synthetic mixed blocking conflict.",
    })
    with pytest.raises(SchedulingValidationError):
        validate_scheduling_result(mixed_blocked)

    declined_decisions = []
    for conflict in initial["conflicts"]:
        declined_decisions.append({
            "conflict_id": conflict["conflict_id"],
            "status": "declined",
            "explicit_rider_confirmation": False,
        })
    declined = run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": declined_decisions})
    assert declined["status"] == "confirmation_required"
    declared_declined = [item for item in declined["confirmations"] if item["status"] == "declined"]
    assert declared_declined


def test_outside_target_and_too_short_overlap_is_one_combined_conflict():
    plan = plan_request(**{"soft_preferences.weekday_targets.mon": 30})
    submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)

    short_plan = plan
    short_initial = run_synthetic_scheduling_mechanics(short_plan, submission, complete, {"confirmations": []})
    selected_monday = selection_decisions(short_initial, target_weekday="mon")
    short_result = run_synthetic_scheduling_mechanics(
        short_plan, submission, complete, {"confirmations": selected_monday}
    )
    combined = [item for item in short_result["conflicts"] if item["kind"] == "outside_weekday_target_and_too_short_window"]
    assert len(combined) == 1
    assert combined[0]["reason_code"] == "OUTSIDE_WEEKDAY_TARGET_AND_TOO_SHORT_WINDOW"
    assert combined[0]["rider_action"] == "explicit_confirmation"
    assert combined[0]["blocks_scheduling"] is False
    assert combined[0]["requires_explicit_rider_confirmation"] is True
    assert "30-minute weekday availability window" in combined[0]["message"]
    same_session = [
        item for item in short_result["conflicts"]
        if item.get("planned_session_key") == combined[0]["planned_session_key"]
        and item.get("date") == combined[0]["date"]
        and item["kind"] in {"outside_weekday_target", "outside_weekday_target_and_too_short_window"}
    ]
    assert len(same_session) == 1
    combined_confirmations = [
        item for item in short_result["confirmations"]
        if item["conflict_id"] == combined[0]["conflict_id"]
    ]
    assert len(combined_confirmations) == 1

    confirmed = {"confirmations": selected_monday + confirmation_decisions(short_result)}
    final = run_synthetic_scheduling_mechanics(short_plan, submission, complete, confirmed)
    assert final["status"] == "blocked"
    assert final["conflicts"][0]["kind"] == "resolved_slot_engine_contract_unavailable"
    assert final["status"] != "ready_for_engine"


def test_unchecked_days_receive_no_sessions_and_entered_hours_reach_scheduler():
    submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)
    plan = plan_request()
    result = run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": []})
    targets = plan["soft_preferences"]["weekday_targets"]
    assert set(targets) == {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
    assert result["placement_alternatives"]
    assert all(
        targets[alternative["weekday"]] > 0
        for alternative in result["placement_alternatives"]
    )
    assert all(
        alternative["weekday"] in {"mon", "wed", "sat", "sun"}
        for alternative in result["placement_alternatives"]
    )

    short_plan = plan_request(**{"soft_preferences.weekday_targets.mon": 30})
    short_initial = run_synthetic_scheduling_mechanics(short_plan, submission, complete, {"confirmations": []})
    selected_monday = selection_decisions(short_initial, target_weekday="mon")
    short_result = run_synthetic_scheduling_mechanics(
        short_plan, submission, complete, {"confirmations": selected_monday}
    )
    assert any(
        item["kind"] == "outside_weekday_target_and_too_short_window"
        and "30-minute weekday availability window" in item["message"]
        for item in short_result["conflicts"]
    )

    no_days = plan_request(**{
        "soft_preferences.weekday_targets.mon": 0,
        "soft_preferences.weekday_targets.wed": 0,
        "soft_preferences.weekday_targets.sat": 0,
        "soft_preferences.weekday_targets.sun": 0,
    })
    blocked = run_synthetic_scheduling_mechanics(no_days, submission, complete, {"confirmations": []})
    assert blocked["status"] == "blocked"
    assert any(item["reason_code"] == "NO_AVAILABLE_DAYS" for item in blocked["conflicts"])
    assert blocked["placement_alternatives"] == []

    unavailable_long = plan_request(**{"soft_preferences.weekday_targets.sat": 0})
    blocked_long = run_synthetic_scheduling_mechanics(unavailable_long, submission, complete, {"confirmations": []})
    assert blocked_long["status"] == "blocked"
    assert any(item["reason_code"] == "LONG_RIDE_DAY_UNAVAILABLE" for item in blocked_long["conflicts"])
    assert blocked_long["placement_alternatives"] == []


def test_structured_experience_changes_scheduling_output_without_bypassing_constraints():
    base_submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)
    outputs = {}
    for experience in (
        "New to structured training",
        "Some structured rides",
        "Experienced with structured training",
    ):
        submission = deepcopy(base_submission)
        submission["rider_corrections"]["structured_experience"] = experience
        plan = plan_request(
            structured_experience=experience,
            **{"hard_constraints.max_sessions_per_week": 6},
        )
        result = run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": []})
        outputs[experience] = result
        assert result["status"] == "confirmation_required"
        assert result["placement_alternatives"]
        assert all(
            alternative["duration_minutes"] == 45
            for alternative in result["placement_alternatives"]
        )

    counts = {
        experience: len({alternative["session_key"] for alternative in result["placement_alternatives"]})
        for experience, result in outputs.items()
    }
    assert counts == {
        "New to structured training": 3,
        "Some structured rides": 4,
        "Experienced with structured training": 5,
    }
    assert len({
        result["result_id"] for result in outputs.values()
    }) == 3
    assert len({
        frozenset(alternative["session_key"] for alternative in result["placement_alternatives"])
        for result in outputs.values()
    }) == 3

    experienced_submission = deepcopy(base_submission)
    experienced_submission["rider_corrections"]["structured_experience"] = "Experienced with structured training"
    capped = plan_request(
        structured_experience="Experienced with structured training",
        **{"hard_constraints.max_sessions_per_week": 5},
    )
    capped_result = run_synthetic_scheduling_mechanics(capped, experienced_submission, complete, {"confirmations": []})
    assert capped_result["status"] == "blocked"
    assert any(item["reason_code"] == "SESSION_CAP_EXCEEDED" for item in capped_result["conflicts"])
    assert capped_result["placement_alternatives"] == []


def test_result_schema_conditional_invariants_and_application_cross_references():
    validators = make_contract_validators()
    pending = load(PENDING_EXAMPLE)
    ready = load(READY_EXAMPLE)

    validate_scheduling_result(pending)
    validate_scheduling_result(ready)

    blocked_with_slot = deepcopy(ready)
    blocked_with_slot["status"] = "blocked"
    blocked_with_slot["conflicts"] = [{
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "kind": "resolved_slot_engine_contract_unavailable",
        "blocks_scheduling": True,
        "rider_action": "resolve_blocking_condition",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "RESOLVED_SLOT_ENGINE_INPUT_CONTRACT_NOT_APPROVED",
        "message": "blocked result must have empty planned_slots",
    }]
    assert validators["scheduling-result"].is_valid(blocked_with_slot) is False

    synthetic_ready = deepcopy(ready)
    synthetic_ready["synthetic"] = True
    synthetic_ready["test_only"] = True
    assert validators["scheduling-result"].is_valid(synthetic_ready) is False

    test_only_slot = deepcopy(ready)
    test_only_slot["planned_slots"][0]["duration_source"]["approval_status"] = "test-only"
    test_only_slot["planned_slots"][0]["duration_source"]["duration_rule_status"] = "test-only"
    assert validators["scheduling-result"].is_valid(test_only_slot) is False

    temporary_hard = deepcopy(ready)
    temporary_hard["conflicts"] = [{
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "kind": "hard_constraint",
        "blocks_scheduling": False,
        "rider_action": "adjust_schedule",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "SYNTHETIC_INVALID",
        "message": "hard conflicts must block",
    }]
    assert validators["scheduling-result"].is_valid(temporary_hard) is False

    bad_reference = deepcopy(pending)
    bad_reference["confirmations"][0]["conflict_id"] = "12345678-1234-4123-8123-123456789012"
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(bad_reference)
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"

    bad_selection = deepcopy(pending)
    bad_selection["confirmations"][0].update({
        "status": "confirmed",
        "explicit_rider_confirmation": True,
        "confirmed_at": SELECTION_TIME,
        "selected_alternative_id": "12345678-1234-4123-8123-123456789012",
    })
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(bad_selection)
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"

    bad_provenance = deepcopy(ready)
    bad_provenance["planned_slots"][0]["duration_source"]["rule_set_version"] = "different-version"
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(bad_provenance)
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"

    bad_hash = run_synthetic_scheduling_mechanics(
        plan_request(), load(SUBMISSION_FIXTURE), load(COMPLETE_FIXTURE), {"confirmations": []}
    )
    bad_hash["input_hash"] = "sha256:" + "f" * 64
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(
            bad_hash,
            planning_request=plan_request(),
            preserved_submission=load(SUBMISSION_FIXTURE),
            rule_set=load(COMPLETE_FIXTURE),
            rider_decisions={"confirmations": []},
        )
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"


def test_validation_rejects_dangling_session_and_conflict_alternative_mismatches():
    pending = load(PENDING_EXAMPLE)

    dangling_session = deepcopy(pending)
    dangling_session["conflicts"][0]["planned_session_key"] = "***"
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(dangling_session)
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"

    bad_weekday = deepcopy(pending)
    bad_weekday["placement_alternatives"][0]["weekday"] = "fri"
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(bad_weekday)
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"

    bad_week = deepcopy(pending)
    bad_week["placement_alternatives"][0]["week"] = 2
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(bad_week)
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"

    mismatch = deepcopy(pending)
    alternative = mismatch["placement_alternatives"][0]
    mismatch["conflicts"].append({
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "kind": "outside_weekday_target",
        "blocks_scheduling": False,
        "rider_action": "explicit_confirmation",
        "requires_explicit_rider_confirmation": True,
        "requires_alternative_selection": False,
        "reason_code": "NO_WEEKDAY_TARGET",
        "message": "synthetic tampered date/weekday",
        "planned_session_key": alternative["session_key"],
        "date": "2027-01-05",
        "weekday": "tue",
        "alternative_id": alternative["alternative_id"],
    })
    mismatch["confirmations"].append({
        "confirmation_id": "12121212-1212-4212-8212-121212121212",
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "status": "pending",
        "explicit_rider_confirmation": False,
    })
    with pytest.raises(SchedulingValidationError) as error:
        validate_scheduling_result(mismatch)
    assert error.value.diagnostics[0]["code"] == "SCHEDULING_RESULT_REFERENCE_INVALID"

    blocked_confirmation = deepcopy(load(READY_EXAMPLE))
    blocked_confirmation["status"] = "blocked"
    blocked_confirmation["conflicts"] = [{
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "kind": "hard_constraint",
        "blocks_scheduling": True,
        "rider_action": "adjust_schedule",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "SYNTHETIC_BLOCK",
        "message": "hard block must reject confirmations",
    }]
    blocked_confirmation["confirmations"] = [{
        "confirmation_id": "99999999-9999-4999-8999-999999999999",
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "status": "confirmed",
        "explicit_rider_confirmation": True,
        "confirmed_at": CONFIRM_TIME,
    }]
    with pytest.raises(SchedulingValidationError):
        validate_scheduling_result(blocked_confirmation)


def test_ready_for_engine_example_validates_but_runtime_never_returns_ready():
    ready = validate_scheduling_result(load(READY_EXAMPLE))
    assert ready["status"] == "ready_for_engine"
    assert ready["synthetic"] is False and ready["test_only"] is False
    plan = plan_request()
    submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)
    draft = load(DRAFT_FIXTURE)
    for result in (
        schedule_planning_request(plan, submission, draft, {"confirmations": []}),
        schedule_planning_request(plan, submission, complete, {"confirmations": []}),
        run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": []}),
    ):
        assert result["status"] != "ready_for_engine"
        assert result["planned_slots"] == []


def test_notes_excluded_from_result_and_canonical_hash_and_preserved_submission_unchanged():
    plan = plan_request()
    submission = load(SUBMISSION_FIXTURE)
    note = "synthetic-private-note-sentinel-abc123"
    submission["imported_values"]["availability_notes"] = note
    original = deepcopy(submission)
    result = run_synthetic_scheduling_mechanics(plan, submission, load(COMPLETE_FIXTURE), {"confirmations": []})
    assert submission == original
    assert note not in json.dumps(result, sort_keys=True)
    assert "availability_notes" not in json.dumps(result, sort_keys=True)
    baseline_submission = load(SUBMISSION_FIXTURE)
    baseline = run_synthetic_scheduling_mechanics(plan, baseline_submission, load(COMPLETE_FIXTURE), {"confirmations": []})
    assert result["input_hash"] == baseline["input_hash"]
    assert result["result_id"] == baseline["result_id"]
    assert result == baseline


def test_determinism_changed_input_identity_and_fresh_process_equality():
    plan = plan_request()
    submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)
    first = run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": []})
    second = run_synthetic_scheduling_mechanics(deepcopy(plan), deepcopy(submission), deepcopy(complete), {"confirmations": []})
    assert first == second
    assert first["input_hash"].startswith("sha256:")

    changed_plan = deepcopy(plan)
    changed_plan["plan_start_date"] = "2027-01-11"
    changed = run_synthetic_scheduling_mechanics(changed_plan, submission, complete, {"confirmations": []})
    assert changed["input_hash"] != first["input_hash"]
    assert changed["result_id"] != first["result_id"]
    assert {alt["alternative_id"] for alt in changed["placement_alternatives"]}.isdisjoint(
        {alt["alternative_id"] for alt in first["placement_alternatives"]}
    )

    changed_rule = complete_rule_set(version="0.1.0-test-changed")
    changed_rule_result = run_synthetic_scheduling_mechanics(plan, submission, changed_rule, {"confirmations": []})
    assert changed_rule_result["input_hash"] != first["input_hash"]
    assert changed_rule_result["result_id"] != first["result_id"]

    selected_decisions = {"confirmations": selection_decisions(first)}
    selected = run_synthetic_scheduling_mechanics(plan, submission, complete, selected_decisions)
    selected_again = run_synthetic_scheduling_mechanics(plan, submission, complete, selected_decisions)
    assert selected == selected_again
    assert selected["input_hash"] != first["input_hash"]

    script = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "from trainair_scheduling import run_synthetic_scheduling_mechanics\n"
        "plan = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))\n"
        "sub = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))\n"
        "rules = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8'))\n"
        "result = run_synthetic_scheduling_mechanics(plan, sub, rules, {'confirmations': []})\n"
        "print(json.dumps(result, sort_keys=True))\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    processes = [
        subprocess.run(
            [sys.executable, "-c", script, str(PLAN_EXAMPLE), str(SUBMISSION_FIXTURE), str(COMPLETE_FIXTURE)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        for _ in range(2)
    ]
    fresh_one = json.loads(processes[0].stdout)
    fresh_two = json.loads(processes[1].stdout)
    assert fresh_one == fresh_two == first


def test_synthetic_quarantine_boundary_and_pure_engine_no_scheduling_import():
    plan = plan_request()
    submission = load(SUBMISSION_FIXTURE)
    complete = load(COMPLETE_FIXTURE)
    draft = load(DRAFT_FIXTURE)

    result = run_synthetic_scheduling_mechanics(plan, submission, complete, {"confirmations": []})
    assert result["synthetic"] is True and result["test_only"] is True
    assert result["status"] != "ready_for_engine"
    assert not {"plan_id", "sessions", "workouts", "actionable_output"} & set(result)

    with pytest.raises(SyntheticSchedulingError):
        run_synthetic_scheduling_mechanics(plan, submission, draft, {"confirmations": []})
    non_synthetic = deepcopy(complete)
    non_synthetic["synthetic"] = False
    non_synthetic["content_hash"] = canonical_hash(non_synthetic)
    with pytest.raises(SyntheticSchedulingError):
        run_synthetic_scheduling_mechanics(plan, submission, non_synthetic, {"confirmations": []})

    scheduling_text = (ROOT / "src/trainair_scheduling.py").read_text(encoding="utf-8")
    assert "from trainair_engine.engine import" not in scheduling_text
    assert "trainair_onboarding" not in scheduling_text
    assert "random" not in scheduling_text and "uuid4" not in scheduling_text and "datetime.now" not in scheduling_text
    assert "from trainair_engine.engine import" not in scheduling_text
    for path in (ROOT / "src/trainair_engine").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "trainair_scheduling" not in text
        assert "SchedulingValidationError" not in text

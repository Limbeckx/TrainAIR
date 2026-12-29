"""Draft generation contract, engine, persistence, API and regression tests."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
import sqlite3
from uuid import uuid4

import pytest

from test_session_feedback import (
    LocalApi,
    confirmed_identity,
    create_plan,
    load,
    make_plan,
    placements_by_session,
)
from trainair_contracts import ValidatedEngine, make_contract_validators
from trainair_generation import GenerationError, generate_resolved_engine_input
from trainair_scheduling import planned_session_templates

ROOT = Path(__file__).resolve().parents[2]
RULE_FIXTURE = ROOT / "docs" / "engine" / "rules" / "test-fixtures" / "raise-ftp-8w.complete.test-only.json"


@pytest.fixture()
def api(tmp_path):
    server = LocalApi(tmp_path / "trainair.sqlite3")
    try:
        yield server
    finally:
        server.close()


def _duration_source(rule_set: dict) -> dict:
    return {
        "rule_set_id": rule_set["rule_set_id"],
        "rule_set_version": rule_set["version"],
        "content_hash": rule_set["content_hash"],
        "approval_status": "test-only",
        "duration_rule": "session_duration_minutes",
        "duration_rule_status": "test-only",
    }


def _slot(rule_set: dict, *, session_key: str, alt_id: str, week: int, family: str,
          template_index: int, scheduled_date: str, duration_minutes: int,
          environment: str, variant: str | None = None) -> dict:
    slot = {
        "session_key": session_key,
        "alternative_id": alt_id,
        "week": week,
        "family": family,
        "template_index": template_index,
        "scheduled_date": scheduled_date,
        "duration_minutes": duration_minutes,
        "duration_source": _duration_source(rule_set),
        "environment": environment,
    }
    if variant:
        slot["variant"] = variant
    return slot


def _resolved_input(canonical_input: dict, rule_set: dict, slots: list[dict]) -> dict:
    value = deepcopy(canonical_input)
    value["planning_reference"] = {
        "plan_id": "33333333-3333-4333-8333-333333333333",
        "plan_version_id": "55555555-5555-4555-8555-555555555555",
        "plan_version_number": 1,
        "scheduling_result_id": "77777777-7777-4777-8777-777777777778",
        "scheduling_input_hash": "sha256:" + "a" * 64,
    }
    value["resolved_slots"] = slots
    return value


def test_engine_generates_only_resolved_slots_with_confirmed_date_duration_environment(
    canonical_input, complete_rule_set, contract_validator
):
    slots = [
        _slot(
            complete_rule_set,
            session_key="session-sweet-spot",
            alt_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            week=1,
            family="threshold_development",
            variant="sweet_spot",
            template_index=1,
            scheduled_date="2027-01-08",
            duration_minutes=33,
            environment="indoor",
        ),
        _slot(
            complete_rule_set,
            session_key="session-long",
            alt_id="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            week=1,
            family="long_endurance",
            template_index=3,
            scheduled_date="2027-01-16",
            duration_minutes=75,
            environment="outdoor",
        ),
    ]
    engine_input = _resolved_input(canonical_input, complete_rule_set, slots)
    first = ValidatedEngine().generate_plan(engine_input, complete_rule_set)
    second = ValidatedEngine().generate_plan(deepcopy(engine_input), complete_rule_set)
    assert first == second
    assert first["status"] == "generated"
    assert first["synthetic"] is True and first["test_only"] is True
    assert not list(contract_validator("engine-output").iter_errors(first))
    assert len(first["sessions"]) == 2 == len(first["workouts"])
    by_key = {session["session_key"]: session for session in first["sessions"]}
    assert set(by_key) == {"session-sweet-spot", "session-long"}
    sweet = by_key["session-sweet-spot"]
    assert sweet["scheduled_date"] == "2027-01-08"
    assert sweet["duration_minutes"] == 33
    assert sweet["environment"] == "indoor"
    assert sweet["session_intent"] == "sweet_spot"
    assert sweet["session_family"] == "threshold_development"
    assert sweet["template_reference"] == {
        "week": 1, "family": "threshold_development", "variant": "sweet_spot", "template_index": 1,
    }
    assert sweet["target_power_range"] == {"low": 0.88, "high": 0.94}
    assert sweet["intensity"]["power_ftp_fraction"] == 0.91
    long = by_key["session-long"]
    assert long["scheduled_date"] == "2027-01-16"
    assert long["duration_minutes"] == 75
    assert long["environment"] == "outdoor"
    assert long["session_intent"] == "long_endurance"
    assert long["target_power_range"] == {"low": 0.56, "high": 0.75}
    workouts = {workout["workout_id"]: workout for workout in first["workouts"]}
    assert workouts[sweet["workout_id"]]["steps"][0]["duration_seconds"] == 33 * 60
    assert workouts[long["workout_id"]]["steps"][0]["duration_seconds"] == 75 * 60
    assert not list(contract_validator("training-session").iter_errors(sweet))
    # Reordering resolved_slots preserves stable session/workout identities and preserves content.
    reordered = _resolved_input(canonical_input, complete_rule_set, list(reversed(slots)))
    reordered_result = ValidatedEngine().generate_plan(reordered, complete_rule_set)
    for original, reordered_session in zip(first["sessions"], reordered_result["sessions"]):
        assert reordered_session["session_id"] == original["session_id"]
        assert reordered_session["workout_id"] == original["workout_id"]
        assert {key: value for key, value in reordered_session.items() if key != "plan_id"} == {
            key: value for key, value in original.items() if key != "plan_id"
        }
    assert reordered_result["workouts"] == first["workouts"]


def test_engine_resolved_slots_fail_closed_for_template_errors_without_partial_output(
    canonical_input, complete_rule_set
):
    valid_slot = _slot(
        complete_rule_set,
        session_key="session-a",
        alt_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        week=1,
        family="endurance",
        template_index=0,
        scheduled_date="2027-01-05",
        duration_minutes=45,
        environment="outdoor",
    )
    missing_template = deepcopy(valid_slot)
    missing_template["family"] = "unknown_family"
    cases = [
        ("TEMPLATE_NOT_FOUND", [missing_template]),
        ("DUPLICATE_RESOLVED_SLOT", [valid_slot, deepcopy(valid_slot)]),
        ("AMBIGUOUS_TEMPLATE_MATCH", [
            valid_slot,
            _slot(
                complete_rule_set,
                session_key="session-b",
                alt_id="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                week=1,
                family="endurance",
                template_index=0,
                scheduled_date="2027-01-06",
                duration_minutes=45,
                environment="outdoor",
            ),
        ]),
    ]
    for expected_code, slots in cases:
        result = ValidatedEngine().generate_plan(
            _resolved_input(canonical_input, complete_rule_set, slots),
            complete_rule_set,
        )
        assert result["status"] == "blocked", (expected_code, result)
        assert "sessions" not in result and "workouts" not in result and "plan_id" not in result
        assert expected_code in {item["code"] for item in result["diagnostics"]}

    no_reference = _resolved_input(canonical_input, complete_rule_set, [valid_slot])
    del no_reference["planning_reference"]
    with pytest.raises(Exception):
        ValidatedEngine().generate_plan(no_reference, complete_rule_set)
    empty = _resolved_input(canonical_input, complete_rule_set, [])
    empty_result = ValidatedEngine().generate_plan(empty, complete_rule_set)
    assert empty_result["status"] == "blocked"
    assert "sessions" not in empty_result and "workouts" not in empty_result
    assert "RESOLVED_SLOTS_EMPTY" in {item["code"] for item in empty_result["diagnostics"]}


def test_runtime_generation_requires_resolved_slots(canonical_input, complete_rule_set):
    validators = make_contract_validators()
    assert not list(validators["engine-input"].iter_errors(canonical_input))
    with pytest.raises(GenerationError) as error:
        generate_resolved_engine_input(
            engine_input=canonical_input,
            rule_set=complete_rule_set,
            validators=validators,
        )
    assert error.value.code == "RESOLVED_SLOTS_REQUIRED"
    with pytest.raises(GenerationError) as error:
        generate_resolved_engine_input(
            engine_input={"resolved_slots": []},
            rule_set=complete_rule_set,
            validators=validators,
        )
    assert error.value.code == "RESOLVED_SLOTS_REQUIRED"


def test_api_generate_persists_projection_restart_staleness_409_and_versions(api, tmp_path):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    identity = confirmed_identity(created)
    status, generated = api.post(f"/api/plans/{plan_id}/generate", {
        "expected_revision": created["revision"],
    })
    assert status == 200, generated
    assert generated["plan"]["revision"] == 2
    generation = generated["generation"]
    assert generated["latest_generation"] == generation
    assert generation["draft"] is True and generation["stale"] is False and generation["read_only"] is False
    assert generation["version_id"] == created["current_version"]["version_id"]
    assert generation["engine_input"]["planning_reference"] == {
        "plan_id": plan_id,
        "plan_version_id": created["current_version"]["version_id"],
        "plan_version_number": 1,
        "scheduling_result_id": created["scheduling_result"]["result_id"],
        "scheduling_input_hash": created["scheduling_result"]["input_hash"],
    }
    assert len(generation["engine_input"]["resolved_slots"]) == 1
    resolved = generation["engine_input"]["resolved_slots"][0]
    assert resolved["session_key"] == identity["session_key"]
    assert resolved["alternative_id"] == identity["alternative_id"]
    assert resolved["scheduled_date"] == "2027-01-09"
    assert resolved["duration_minutes"] == 45
    assert resolved["environment"] == "outdoor"
    assert generation["engine_output"]["status"] == "generated"
    assert generation["engine_output"]["synthetic"] is True
    assert generation["engine_output"]["test_only"] is True
    assert len(generation["engine_output"]["sessions"]) == 1
    session = generation["engine_output"]["sessions"][0]
    assert session["session_key"] == identity["session_key"]
    assert session["scheduled_date"] == "2027-01-09"
    assert session["duration_minutes"] == 45
    assert session["environment"] == "outdoor"
    assert generation["actionability_assessment"]["actionable"] is False
    assert generation["actionability_assessment"]["blockers"]
    assert generation["input_hash"] == generation["engine_output"]["input_hash"]
    assert generation["scheduling_input_hash"] == created["scheduling_result"]["input_hash"]

    status, fetched = api.get(f"/api/plans/{plan_id}")
    assert status == 200 and fetched["latest_generation"] == generation
    status, version_one = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200 and version_one["read_only"] is False
    assert version_one["latest_generation"] == generation

    # Persistence across API restart.
    restarted = LocalApi(tmp_path / "trainair.sqlite3")
    try:
        status, restored = restarted.get(f"/api/plans/{plan_id}")
        assert status == 200 and restored["latest_generation"] == generation
    finally:
        restarted.close()

    # Feedback alone must not make the generation stale.
    status, feedback = api.post(f"/api/plans/{plan_id}/session-feedback", {
        "expected_revision": 2,
        "session_identity": identity,
        "status": "completed",
        "rpe": 7,
    })
    assert status == 200, feedback
    assert feedback["latest_generation"]["stale"] is False
    assert api.get(f"/api/plans/{plan_id}")[1]["latest_generation"]["stale"] is False

    # Scheduling decision change makes the latest generation stale.
    result = created["scheduling_result"]
    selection = next(item for item in result["conflicts"] if item["requires_alternative_selection"])
    alternatives = [
        item for item in result["placement_alternatives"]
        if item["session_key"] == selection["planned_session_key"]
    ]
    decision = {
        "conflict_id": selection["conflict_id"],
        "status": "confirmed",
        "explicit_rider_confirmation": True,
        "confirmed_at": "2026-12-28T11:00:00Z",
        "selected_alternative_id": alternatives[0]["alternative_id"],
    }
    status, decided = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": [decision]},
        "expected_revision": 3,
    })
    assert status == 200, decided
    assert decided["latest_generation"]["stale"] is True
    assert api.get(f"/api/plans/{plan_id}")[1]["latest_generation"]["stale"] is True

    # Stale revision and client-supplied engine input are rejected.
    status, error = api.post(f"/api/plans/{plan_id}/generate", {"expected_revision": 3})
    assert status == 409 and error["error"] == "conflict"
    status, error = api.post(f"/api/plans/{plan_id}/generate", {
        "expected_revision": decided["plan"]["revision"],
        "engine_input": generation["engine_input"],
    })
    assert status == 400 and error["error"] == "invalid_request_shape"

    # Regeneration after a decision change includes the newly confirmed placement.
    status, regenerated = api.post(f"/api/plans/{plan_id}/generate", {
        "expected_revision": decided["plan"]["revision"],
    })
    assert status == 200, regenerated
    new_generation = regenerated["generation"]
    assert new_generation["generation_id"] != generation["generation_id"]
    assert new_generation["stale"] is False
    assert len(new_generation["engine_input"]["resolved_slots"]) == 2
    assert len(new_generation["engine_output"]["sessions"]) == 2
    keys = {session["session_key"] for session in new_generation["engine_output"]["sessions"]}
    assert identity["session_key"] in keys
    assert alternatives[0]["session_key"] in keys
    status, latest = api.get(f"/api/plans/{plan_id}")
    assert latest["latest_generation"]["generation_id"] == new_generation["generation_id"]
    revision = regenerated["plan"]["revision"]

    # New version starts without a current generation; old version generation stays read-only.
    status, adjusted = api.post("/api/schedule", {
        "planning_request": created["current_version"]["planning_request"],
        "rider_decisions": {"confirmations": []},
        "plan_id": plan_id,
        "expected_revision": revision,
        "expected_version": 1,
        "change_reason": "Generate on new version",
    })
    assert status == 200, adjusted
    assert adjusted["plan"]["current_version_number"] == 2
    assert adjusted["latest_generation"] is None
    status, version_two = api.get(f"/api/plans/{plan_id}/versions/2")
    assert version_two["latest_generation"] is None and version_two["read_only"] is False
    status, old_version = api.get(f"/api/plans/{plan_id}/versions/1")
    assert old_version["read_only"] is True
    assert old_version["latest_generation"]["generation_id"] == new_generation["generation_id"]
    assert old_version["latest_generation"]["read_only"] is True

    # Existing feedback carry-forward remains intact on the new version.
    carried = adjusted["session_feedback"]
    assert len(carried) == 1
    assert carried[0]["status"] == "completed" and carried[0]["rpe"] == 7
    assert carried[0]["source_version_number"] == 1

    # Explicit regeneration for the new version works and keeps earlier version intact.
    status, v2_generated = api.post(f"/api/plans/{plan_id}/generate", {
        "expected_revision": adjusted["plan"]["revision"],
    })
    assert status == 200, v2_generated
    assert v2_generated["generation"]["version_number"] == 2
    assert v2_generated["generation"]["version_id"] == adjusted["current_version"]["version_id"]
    status, still_old = api.get(f"/api/plans/{plan_id}/versions/1")
    assert still_old["latest_generation"]["generation_id"] == new_generation["generation_id"]

    # Append-only generation rows: initial + regenerated + v2.
    connection = sqlite3.connect(tmp_path / "trainair.sqlite3")
    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM plan_generations WHERE plan_id = ?", (plan_id,)
        ).fetchone()[0]
    finally:
        connection.close()
    assert count == 3


def test_api_generation_rejects_plan_without_confirmed_placements(api):
    _saved, _plan, created = create_plan(api, **{
        "hard_constraints.max_sessions_per_week": 1,
    })
    assert created["scheduling_result"]["status"] == "blocked"
    status, error = api.post(f"/api/plans/{created['plan_id']}/generate", {
        "expected_revision": created["revision"],
    })
    assert status == 422 and error["error"] == "RESOLVED_SLOTS_REQUIRED"


def test_migration_004_preserves_schema3_database(tmp_path):
    old_migrations = tmp_path / "old_migrations"
    old_migrations.mkdir()
    for name in ("001_initial.sql", "002_indexes.sql", "003_session_feedback.sql"):
        shutil.copy(ROOT / "migrations" / name, old_migrations / name)
    db_path = tmp_path / "schema3.sqlite3"
    from trainair_storage import SQLiteSingleRiderStore, migrate_database
    old = SQLiteSingleRiderStore(db_path, migrations_dir=old_migrations)
    try:
        assert old.schema_versions() == [1, 2, 3]
    finally:
        old.close()
    assert migrate_database(db_path) == [4, 5, 6]
    store = SQLiteSingleRiderStore(db_path)
    try:
        assert store.schema_versions() == [1, 2, 3, 4, 5, 6]
        tables = {
            row[0] for row in store._connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert "plan_generations" in tables
        fks = store._connection.execute("PRAGMA foreign_key_list(plan_generations)").fetchall()
        assert {row["table"] for row in fks} == {"saved_plans", "plan_versions"}
    finally:
        store.close()


def test_generation_engine_input_uses_stable_template_identities_from_seed():
    rule_set = load(RULE_FIXTURE)
    planning_request = load(ROOT / "docs" / "contracts" / "examples" / "planning-request.synthetic-example.json")
    template = planned_session_templates(
        planning_request,
        rule_set,
        duration_minutes=45,
        identity_seed=planning_request["request_id"],
    )
    assert template
    assert all("session_key" in item and "template_index" in item for item in template)
    assert len({item["session_key"] for item in template}) == len(template)


def _confirm_all_conflicts(result: dict) -> dict:
    decisions = []
    for conflict in result["conflicts"]:
        if conflict.get("requires_alternative_selection"):
            alternatives = [
                item for item in result["placement_alternatives"]
                if item["session_key"] == conflict["planned_session_key"]
            ]
            assert alternatives
            decision = {
                "conflict_id": conflict["conflict_id"],
                "status": "confirmed",
                "explicit_rider_confirmation": True,
                "confirmed_at": "2026-12-28T12:30:00Z",
                "selected_alternative_id": alternatives[0]["alternative_id"],
            }
        elif conflict.get("requires_explicit_rider_confirmation"):
            decision = {
                "conflict_id": conflict["conflict_id"],
                "status": "confirmed",
                "explicit_rider_confirmation": True,
                "confirmed_at": "2026-12-28T12:30:00Z",
            }
        else:
            continue
        decisions.append(decision)
    return {"confirmations": decisions}


def test_api_confirm_all_placements_preserves_cards_and_generates_draft(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    result = created["scheduling_result"]
    assert result["status"] == "confirmation_required"
    assert result["conflicts"]
    decision_payload = _confirm_all_conflicts(result)
    status, decided = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": decision_payload,
        "expected_revision": created["revision"],
    })
    assert status == 200, decided
    terminal = decided["scheduling_result"]
    assert terminal["status"] == "blocked"
    assert terminal["conflicts"][0]["kind"] == "resolved_slot_engine_contract_unavailable"
    assert terminal["planned_slots"] == []
    assert terminal["placement_alternatives"], "confirmed placement context must survive terminal confirmation"
    assert len(terminal["placement_alternatives"]) == len(result["placement_alternatives"])
    assert terminal["confirmations"] and all(
        item["status"] == "confirmed" and item["explicit_rider_confirmation"] is True
        for item in terminal["confirmations"]
    )
    assert terminal["status"] != "ready_for_engine"

    # Reload/GET keeps the confirmed cards available.
    status, fetched = api.get(f"/api/plans/{plan_id}")
    assert status == 200
    assert fetched["current_version"]["scheduling_result"] == terminal

    status, generated = api.post(f"/api/plans/{plan_id}/generate", {
        "expected_revision": decided["plan"]["revision"],
    })
    assert status == 200, generated
    generation = generated["generation"]
    assert generation["stale"] is False
    assert generation["engine_output"]["status"] == "generated"
    assert generation["engine_output"]["synthetic"] is True
    assert generation["engine_output"]["test_only"] is True
    determined_session_keys = {item["session_key"] for item in terminal["placement_alternatives"]}
    assert len(generation["engine_input"]["resolved_slots"]) == len(determined_session_keys)
    assert len(generation["engine_output"]["sessions"]) == len(determined_session_keys)
    assert {item["session_key"] for item in generation["engine_output"]["sessions"]} == determined_session_keys
    eligible_by_key = {
        (item["session_key"], item["alternative_id"]): item
        for item in terminal["placement_alternatives"]
    }
    selected_identity = None
    for decision in decision_payload["confirmations"]:
        if "selected_alternative_id" in decision:
            alternative = next(
                item for item in terminal["placement_alternatives"]
                if item["alternative_id"] == decision["selected_alternative_id"]
            )
            selected_identity = {
                "session_key": alternative["session_key"],
                "alternative_id": alternative["alternative_id"],
            }
            for slot in generation["engine_input"]["resolved_slots"]:
                if slot["session_key"] == alternative["session_key"]:
                    assert slot["alternative_id"] == alternative["alternative_id"]
                    assert slot["scheduled_date"] == alternative["scheduled_date"]
                    assert slot["duration_minutes"] == alternative["duration_minutes"]
                    assert slot["environment"] == alternative["environment"]
                    assert (slot["session_key"], slot["alternative_id"]) in eligible_by_key
            break
    assert selected_identity is not None
    status, feedback = api.post(f"/api/plans/{plan_id}/session-feedback", {
        "expected_revision": generated["plan"]["revision"],
        "session_identity": selected_identity,
        "status": "completed",
        "rpe": 7,
    })
    assert status == 200, feedback
    assert feedback["latest_generation"]["stale"] is False


def test_api_conflict_free_plan_preserves_placements_and_generates_draft(api):
    _saved, _plan, created = create_plan(api, **{
        "soft_preferences.weekday_targets": {
            "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 0,
        },
    })
    result = created["scheduling_result"]
    assert result["status"] == "blocked"
    assert result["conflicts"][0]["kind"] == "resolved_slot_engine_contract_unavailable"
    assert result["confirmations"] == []
    assert result["placement_alternatives"]
    assert len({item["session_key"] for item in result["placement_alternatives"]}) == 4
    assert all(
        len([item for item in result["placement_alternatives"] if item["session_key"] == key]) == 1
        for key in {item["session_key"] for item in result["placement_alternatives"]}
    )
    status, generated = api.post(f"/api/plans/{created['plan_id']}/generate", {
        "expected_revision": created["revision"],
    })
    assert status == 200, generated
    generation = generated["generation"]
    assert generation["stale"] is False
    assert len(generation["engine_input"]["resolved_slots"]) == 4
    assert len(generation["engine_output"]["sessions"]) == 4
    assert all(
        session["scheduled_date"][:10] in {
            alternative["scheduled_date"]
            for alternative in result["placement_alternatives"]
            if alternative["session_key"] == session["session_key"]
        }
        for session in generation["engine_output"]["sessions"]
    )


def test_api_pending_and_declined_placements_excluded_from_resolved_slots(api):
    _saved, _plan, created = create_plan(api)
    result = created["scheduling_result"]
    assert result["status"] == "confirmation_required"
    pending_sessions = {
        conflict["planned_session_key"]
        for conflict in result["conflicts"]
        if conflict.get("requires_alternative_selection")
    }
    all_sessions = {item["session_key"] for item in result["placement_alternatives"]}
    auto_confirmed = all_sessions - pending_sessions
    assert len(auto_confirmed) == 1

    # Pending multi-option placements must not enter resolved_slots.
    status, generated = api.post(f"/api/plans/{created['plan_id']}/generate", {
        "expected_revision": created["revision"],
    })
    assert status == 200, generated
    first_slots = generated["generation"]["engine_input"]["resolved_slots"]
    assert {slot["session_key"] for slot in first_slots} == auto_confirmed
    assert pending_sessions.isdisjoint({slot["session_key"] for slot in first_slots})

    # Declining a selection keeps it excluded as well.
    conflict = next(
        item for item in result["conflicts"] if item.get("requires_alternative_selection")
    )
    status, declined = api.post(f"/api/plans/{created['plan_id']}/decisions", {
        "rider_decisions": {"confirmations": [{
            "conflict_id": conflict["conflict_id"],
            "status": "declined",
            "explicit_rider_confirmation": False,
        }]},
        "expected_revision": generated["plan"]["revision"],
    })
    assert status == 200, declined
    declined_result = declined["scheduling_result"]
    assert declined_result["status"] == "confirmation_required"
    declined_confirmation = next(
        item for item in declined_result["confirmations"]
        if item["conflict_id"] == conflict["conflict_id"]
    )
    assert declined_confirmation["status"] == "declined"
    status, regenerated = api.post(f"/api/plans/{created['plan_id']}/generate", {
        "expected_revision": declined["plan"]["revision"],
    })
    assert status == 200, regenerated
    second_slots = regenerated["generation"]["engine_input"]["resolved_slots"]
    assert {slot["session_key"] for slot in second_slots} == auto_confirmed
    declined_session = next(
        item["session_key"] for item in declined_result["placement_alternatives"]
        if item["session_key"] == conflict["planned_session_key"]
    )
    assert declined_session not in {slot["session_key"] for slot in second_slots}
    assert len(regenerated["generation"]["engine_output"]["sessions"]) == 1


def test_api_unmatched_template_returns_blocked_generation_without_partial_output(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    version = api.server.store.get_plan_version(plan_id, 1)
    result = deepcopy(version["scheduling_result"])
    grouped = placements_by_session(result)
    single_session_key = next(key for key, alternatives in grouped.items() if len(alternatives) == 1)
    unknown_session_key = "99999999-9999-4999-8999-999999999999"
    for alternative in result["placement_alternatives"]:
        if alternative["session_key"] == single_session_key:
            alternative["session_key"] = unknown_session_key
    result["result_id"] = str(uuid4())
    modified_version = deepcopy(version)
    modified_version["scheduling_result"] = result
    updated_plan = api.server.store.update_saved_plan_decisions(
        plan_id,
        created["revision"],
        version=modified_version,
        result=result,
        decisions=version["rider_decisions"],
    )
    assert updated_plan["revision"] == created["revision"] + 1

    status, generated = api.post(f"/api/plans/{plan_id}/generate", {
        "expected_revision": updated_plan["revision"],
    })
    assert status == 200, generated
    assert generated["plan"]["revision"] == updated_plan["revision"] + 1
    generation = generated["generation"]
    assert generation["stale"] is False
    assert generation["engine_output"]["status"] == "blocked"
    assert not {"plan_id", "sessions", "workouts"} & set(generation["engine_output"])
    assert "TEMPLATE_NOT_FOUND" in {
        item["code"] for item in generation["engine_output"]["diagnostics"]
    }
    resolved = generation["engine_input"]["resolved_slots"]
    assert len(resolved) == 1
    assert resolved[0]["session_key"] == unknown_session_key
    assert resolved[0]["family"] == "__unmatched_template__"
    assert resolved[0]["template_index"] == 999999
    assert generation["actionability_assessment"]["actionable"] is False
    status, restored = api.get(f"/api/plans/{plan_id}")
    assert status == 200
    assert restored["latest_generation"]["generation_id"] == generation["generation_id"]
    assert restored["latest_generation"]["engine_output"]["status"] == "blocked"


def test_generation_rejects_saved_plan_request_submission_profile_mismatch():
    from trainair_generation import generate_draft_from_saved_plan
    from trainair_scheduling import run_synthetic_scheduling_mechanics
    from trainair_rules import load_rule_set

    rule_set = load_rule_set(RULE_FIXTURE)
    submission = load(ROOT / "docs" / "engine" / "fixtures" / "onboarding-submission.confirmed.synthetic.json")
    planning_request = load(ROOT / "docs" / "contracts" / "examples" / "planning-request.synthetic-example.json")
    planning_request["soft_preferences"]["weekday_targets"].update({
        "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 0,
    })
    planning_request["structured_experience"] = "Some structured rides"
    result = run_synthetic_scheduling_mechanics(
        planning_request, submission, rule_set, {"confirmations": []},
    )
    assert result["placement_alternatives"]
    confirmed = [
        {"session_key": item["session_key"], "alternative_id": item["alternative_id"]}
        for item in result["placement_alternatives"]
    ]
    version = {
        "version_id": "55555555-5555-4555-8555-555555555555",
        "version_number": 1,
        "planning_request": {**planning_request, "structured_experience": "New to structured training"},
    }
    with pytest.raises(GenerationError) as error:
        generate_draft_from_saved_plan(
            submission=submission,
            plan_id="33333333-3333-4333-8333-333333333333",
            version=version,
            result=result,
            confirmed_placements=confirmed,
            rule_set=rule_set,
            identity_seed=planning_request["request_id"],
            validators=make_contract_validators(),
        )
    assert error.value.code == "PLANNING_REQUEST_SUBMISSION_MISMATCH"
    assert error.value.status_code == 422

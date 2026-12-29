"""Storage/SQLite migration and optimistic persistence tests."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sqlite3
import uuid

import pytest

from trainair_engine.ports import SaveConflict
from trainair_plans import SavedPlanService
from trainair_scheduling import run_synthetic_scheduling_mechanics
from trainair_storage import (
    SQLiteSingleRiderStore,
    applied_migrations,
    migrate_database,
    resolve_db_path,
)

ROOT = Path(__file__).resolve().parents[2]
SUBMISSION_FIXTURE = ROOT / "docs" / "engine" / "fixtures" / "onboarding-submission.confirmed.synthetic.json"
PLAN_EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "planning-request.synthetic-example.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_numbered_migrations_are_repeatable_and_record_schema_versions(tmp_path):
    db_path = tmp_path / "trainair.sqlite3"
    assert migrate_database(db_path) == [1, 2, 3, 4, 5, 6]
    assert migrate_database(db_path) == []
    assert applied_migrations(db_path) == [1, 2, 3, 4, 5, 6]

    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute("SELECT version FROM schema_version ORDER BY version").fetchall()
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert rows == [(1,), (2,), (3,), (4,), (5,), (6,)]
        assert {
            "schema_version",
            "onboarding_submissions",
            "planning_requests",
            "scheduling_results",
            "rider_decisions",
            "plan_versions",
            "saved_plans",
            "session_feedback",
            "plan_generations",
            "karoo_workout_exports",
        } <= tables
        assert connection.execute("PRAGMA foreign_key_list(plan_versions)").fetchall()
        connection.execute("PRAGMA foreign_keys = ON")
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        connection.close()


def test_migration_applied_at_is_bound_as_a_parameter(tmp_path):
    db_path = tmp_path / "migration_parameter.sqlite3"
    injected_clock_value = "2026-12-27T22:00:00'Z'); DROP TABLE schema_version;--"
    assert migrate_database(db_path, clock=lambda: injected_clock_value) == [1, 2, 3, 4, 5, 6]
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute("SELECT applied_at FROM schema_version ORDER BY version").fetchall()
        assert rows == [
            (injected_clock_value,), (injected_clock_value,), (injected_clock_value,),
            (injected_clock_value,), (injected_clock_value,), (injected_clock_value,),
        ]
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
        ).fetchone() == ("schema_version",)
    finally:
        connection.close()


def test_migration_003_preserves_populated_database_and_adds_feedback_fk(tmp_path):
    old_migrations = tmp_path / "old_migrations"
    old_migrations.mkdir()
    for name in ("001_initial.sql", "002_indexes.sql"):
        shutil.copy(ROOT / "migrations" / name, old_migrations / name)
    db_path = tmp_path / "populated.sqlite3"
    old_store = SQLiteSingleRiderStore(db_path, migrations_dir=old_migrations)
    try:
        saved = load(SUBMISSION_FIXTURE)
        saved["submission_id"] = str(uuid.uuid4())
        saved["confirmed_at"] = "2026-12-27T21:55:00.000Z"
        old_store.save_onboarding_submission(saved)
        plan_request = load(PLAN_EXAMPLE)
        plan_request["request_id"] = str(uuid.uuid4())
        plan_request["source_submission_id"] = saved["submission_id"]
        plan_request["confirmed_at"] = "2026-12-27T21:55:00.000Z"
        plan_request["soft_preferences"]["weekday_targets"] = {
            "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 60,
        }
        plan_request["hard_constraints"]["max_sessions_per_week"] = 6
        rule_set = load(
            ROOT / "docs" / "engine" / "rules" / "test-fixtures" / "raise-ftp-8w.complete.test-only.json"
        )
        decisions = {"confirmations": []}
        result = run_synthetic_scheduling_mechanics(plan_request, saved, rule_set, decisions)
        now = "2026-12-27T22:00:00.000Z"
        plan_id = str(uuid.uuid4())
        version_id = str(uuid.uuid4())
        version = {
            "contract_version": "0.1.0",
            "version_id": version_id,
            "plan_id": plan_id,
            "rider_id": saved["rider_id"],
            "version_number": 1,
            "created_at": now,
            "change_reason": "Initial plan",
            "source": "initial",
            "onboarding_submission": saved,
            "planning_request": plan_request,
            "scheduling_result": result,
            "rider_decisions": decisions,
            "rule_set_reference": result["rule_set_reference"],
            "assessment_placeholders": [{"timing": "start", "week": 1}, {"timing": "week_8", "week": 8}],
        }
        plan = {
            "contract_version": "0.1.0",
            "plan_id": plan_id,
            "rider_id": saved["rider_id"],
            "created_at": now,
            "updated_at": now,
            "current_version_number": 1,
            "current_version_id": version_id,
            "status": result["status"],
            "revision": 1,
            "rule_set_reference": result["rule_set_reference"],
            "versions": [{
                "version_number": 1,
                "version_id": version_id,
                "created_at": now,
                "change_reason": "Initial plan",
                "source": "initial",
            }],
        }
        old_store.create_saved_plan(
            plan,
            version,
            submission=saved,
            planning_request=plan_request,
            result=result,
            decisions=decisions,
        )
        old_revision = 1
        assert old_store.schema_versions() == [1, 2]
    finally:
        old_store.close()

    assert migrate_database(db_path) == [3, 4, 5, 6]
    store = SQLiteSingleRiderStore(db_path)
    try:
        assert store.schema_versions() == [1, 2, 3, 4, 5, 6]
        service = SavedPlanService(store)
        restored = service.get_saved_plan(plan_id)
        assert restored["plan"]["plan_id"] == plan_id
        assert restored["plan"]["revision"] == old_revision
        assert restored["current_version"]["version_id"] == version_id
        assert store.list_session_feedback(plan_id, version_id) == []

        result = restored["current_version"]["scheduling_result"]
        grouped = {}
        for alternative in result["placement_alternatives"]:
            grouped.setdefault(alternative["session_key"], []).append(alternative)
        single = next(items[0] for items in grouped.values() if len(items) == 1)
        identity = {"session_key": single["session_key"], "alternative_id": single["alternative_id"]}
        saved_feedback = service.save_session_feedback(plan_id, {
            "expected_revision": old_revision,
            "session_identity": identity,
            "status": "completed",
            "rpe": 7,
        })
        assert saved_feedback["session_feedback"][0]["status"] == "completed"
        assert saved_feedback["session_feedback"][0]["rpe"] == 7
        assert saved_feedback["session_feedback"][0]["version_id"] == version_id

        with pytest.raises(sqlite3.IntegrityError):
            with store._transaction() as connection:
                store._insert_feedback(connection, {
                    **saved_feedback["session_feedback"][0],
                    "feedback_id": "12345678-1234-4234-8234-123456789012",
                })
    finally:
        store.close()


def test_store_migrates_on_startup_and_environment_path_is_configurable(tmp_path, monkeypatch):
    db_path = tmp_path / "configured" / "trainair.sqlite3"
    monkeypatch.setenv("TRAINAIR_DB_PATH", str(db_path))
    assert resolve_db_path() == str(db_path)
    store = SQLiteSingleRiderStore()
    try:
        assert store.db_path == str(db_path)
        assert store.schema_versions() == [1, 2, 3, 4, 5, 6]
        assert store.migrate() == []
        assert db_path.exists()
    finally:
        store.close()


def test_parameterized_submission_save_and_foreign_keys(tmp_path):
    db_path = tmp_path / "trainair.sqlite3"
    store = SQLiteSingleRiderStore(db_path)
    try:
        submission = load(SUBMISSION_FIXTURE)
        store.save_onboarding_submission(submission)
        assert store.get_onboarding_submission(submission["submission_id"]) == submission

        with pytest.raises(Exception):
            store._connection.execute(
                "INSERT INTO planning_requests (request_id, rider_id, source_submission_id, payload, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                ("bad-request", submission["rider_id"], "missing-submission", "{}", "2026-12-27T22:00:00Z"),
            )
    finally:
        store.close()


def test_optimistic_revision_conflict_directly(tmp_path):
    db_path = tmp_path / "trainair.sqlite3"
    store = SQLiteSingleRiderStore(db_path)
    second_store = SQLiteSingleRiderStore(db_path)
    try:
        service = SavedPlanService(store)
        saved = service.save_onboarding_submission(load(SUBMISSION_FIXTURE))
        plan = load(PLAN_EXAMPLE)
        plan["source_submission_id"] = saved["submission_id"]
        created = service.schedule({"planning_request": plan, "rider_decisions": {"confirmations": []}})
        plan_id = created["plan_id"]
        expected = created["revision"]
        version = created["current_version"]
        result = created["scheduling_result"]
        decisions = {"confirmations": []}

        # First writer persists and increments revision.
        updated = second_store.update_saved_plan_decisions(
            plan_id, expected, version=version, result=result, decisions=decisions
        )
        assert updated["revision"] == expected + 1

        # Second writer with the stale revision must fail without overwriting.
        with pytest.raises(SaveConflict):
            store.update_saved_plan_decisions(
                plan_id, expected, version=version, result=result, decisions=decisions
            )
        assert second_store.get_saved_plan(plan_id)["revision"] == expected + 1
    finally:
        store.close()
        second_store.close()

"""Storage/SQLite migration and optimistic persistence tests."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3

import pytest

from trainair_engine.ports import SaveConflict
from trainair_plans import SavedPlanService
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
    assert migrate_database(db_path) == [1, 2]
    assert migrate_database(db_path) == []
    assert applied_migrations(db_path) == [1, 2]

    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute("SELECT version FROM schema_version ORDER BY version").fetchall()
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert rows == [(1,), (2,)]
        assert {
            "schema_version",
            "onboarding_submissions",
            "planning_requests",
            "scheduling_results",
            "rider_decisions",
            "plan_versions",
            "saved_plans",
        } <= tables
        assert connection.execute("PRAGMA foreign_key_list(plan_versions)").fetchall()
        connection.execute("PRAGMA foreign_keys = ON")
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        connection.close()


def test_migration_applied_at_is_bound_as_a_parameter(tmp_path):
    db_path = tmp_path / "migration_parameter.sqlite3"
    injected_clock_value = "2026-12-27T22:00:00'Z'); DROP TABLE schema_version;--"
    assert migrate_database(db_path, clock=lambda: injected_clock_value) == [1, 2]
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute("SELECT applied_at FROM schema_version ORDER BY version").fetchall()
        assert rows == [(injected_clock_value,), (injected_clock_value,)]
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
        ).fetchone() == ("schema_version",)
    finally:
        connection.close()


def test_store_migrates_on_startup_and_environment_path_is_configurable(tmp_path, monkeypatch):
    db_path = tmp_path / "configured" / "trainair.sqlite3"
    monkeypatch.setenv("TRAINAIR_DB_PATH", str(db_path))
    assert resolve_db_path() == str(db_path)
    store = SQLiteSingleRiderStore()
    try:
        assert store.db_path == str(db_path)
        assert store.schema_versions() == [1, 2]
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

"""Clean-install wheel smoke test.

Run this script from outside the repository with a virtual environment where the
built wheel is installed and with no PYTHONPATH. It exercises every application
module, all packaged resources, migrations and a saved-plan draft generation.
"""

from __future__ import annotations

from copy import deepcopy
from importlib import import_module
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

import trainair_resources

APPLICATION_MODULES = (
    "trainair_contracts",
    "trainair_rules",
    "trainair_onboarding",
    "trainair_actionability",
    "trainair_scheduling",
    "trainair_storage",
    "trainair_plans",
    "trainair_generation",
    "trainair_submission_values",
    "trainair_karoo_export",
    "trainair_resources",
    "trainair_engine",
    "trainair_engine.adaptation",
    "trainair_engine.canonical",
    "trainair_engine.engine",
    "trainair_engine.in_memory",
    "trainair_engine.models",
    "trainair_engine.ports",
    "trainair_engine.rules",
    "trainair_engine.zones",
)


def _verify_installed_imports() -> None:
    prefix = Path(sys.prefix).resolve()
    modules = {}
    for name in APPLICATION_MODULES:
        module = import_module(name)
        module_file = getattr(module, "__file__", None)
        assert module_file, f"{name} has no file location"
        path = Path(module_file).resolve()
        assert path.is_relative_to(prefix), f"{name} imported outside the clean venv: {path}"
        modules[name] = module
    assert not (Path.cwd() / "src" / "trainair_plans.py").exists(), "smoke test must run outside the repository"
    assert not (Path.cwd() / "pyproject.toml").exists(), "smoke test must run outside the repository"
    assert not os.environ.get("PYTHONPATH"), "PYTHONPATH must be unset for the clean-install smoke test"
    return modules


def _verify_resources() -> dict:
    json_resources = trainair_resources.list_files(suffix=".json")
    sql_resources = trainair_resources.list_files(suffix=".sql")
    assert json_resources and all(name.endswith(".json") for name in json_resources)
    assert sql_resources and all(name.endswith(".sql") for name in sql_resources)
    for relative in [*json_resources, *sql_resources]:
        trainair_resources.read_text(relative)
    for relative in json_resources:
        trainair_resources.read_json(relative)

    required_contracts = (
        "onboarding-submission", "goal", "engine-input", "engine-output", "engine-rule-set",
        "training-session", "structured-workout", "rider-feedback", "plan-change-proposal",
        "planning-request", "scheduling-result", "saved-plan", "plan-version", "session-feedback",
    )
    schemas = {
        name for name in required_contracts if f"contracts/{name}.schema.json" in json_resources
    }
    assert len(schemas) == len(required_contracts), schemas
    for required in (
        "rules/rule-set.schema.json",
        "rules/raise-ftp-8w.draft.json",
        "rules/test-fixtures/raise-ftp-8w.complete.test-only.json",
        "rules/test-fixtures/raise-ftp-8w.unresolved.test-only.json",
        "fixtures/onboarding-submission.confirmed.synthetic.json",
        "contracts/examples/planning-request.synthetic-example.json",
    ):
        assert required in json_resources, required
    assert "migrations/001_initial.sql" in sql_resources
    assert "migrations/005_karoo_workout_exports.sql" in sql_resources
    assert "migrations/006_karoo_export_retries.sql" in sql_resources
    assert len(sql_resources) >= 6

    from trainair_contracts import CONTRACTS, make_contract_validators, make_rule_set_validator

    validators = make_contract_validators()
    assert set(validators) == set(CONTRACTS) == schemas
    make_rule_set_validator()
    return trainair_resources.read_json("contracts/examples/planning-request.synthetic-example.json")


def _verify_migrations() -> list[int]:
    from trainair_storage import applied_migrations, migrate_database

    migration_versions = sorted(
        int(relative.rsplit("/", 1)[-1].split("_", 1)[0])
        for relative in trainair_resources.list_files("migrations", ".sql")
    )
    assert migration_versions, "no bundled migrations"
    with tempfile.TemporaryDirectory(prefix="trainair-wheel-smoke-") as directory:
        database = Path(directory) / "smoke.sqlite3"
        assert migrate_database(database) == migration_versions
        assert migrate_database(database) == []
        assert applied_migrations(database) == migration_versions
        connection = sqlite3.connect(database)
        try:
            tables = {
                row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
            export_columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(karoo_workout_exports)")
            }
        finally:
            connection.close()
        assert {
            "schema_version", "saved_plans", "plan_generations", "session_feedback",
            "karoo_workout_exports",
        } <= tables
        assert {"attempt_number", "retry_of_export_id"} <= export_columns
    return migration_versions


def _verify_saved_plan_generation(planning_request_template: dict) -> None:
    from trainair_plans import SavedPlanService
    from trainair_storage import SQLiteSingleRiderStore

    submission = trainair_resources.read_json("fixtures/onboarding-submission.confirmed.synthetic.json")
    planning_request = deepcopy(planning_request_template)
    # Keep one deterministic single-option long placement confirmed while short
    # sessions require explicit selection; generation must still only use the
    # confirmed placement.
    planning_request.setdefault("soft_preferences", {})["weekday_targets"] = {
        "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 60,
    }
    planning_request.setdefault("hard_constraints", {})["max_sessions_per_week"] = 6

    with tempfile.TemporaryDirectory(prefix="trainair-wheel-smoke-") as directory:
        store = SQLiteSingleRiderStore(Path(directory) / "saved-plan.sqlite3")
        try:
            service = SavedPlanService(store)
            saved = service.save_onboarding_submission(submission)
            planning_request["source_submission_id"] = saved["submission_id"]
            created = service.schedule({
                "planning_request": planning_request,
                "rider_decisions": {"confirmations": []},
            })
            plan = created["plan"]
            generation_payload = service.generate_draft(
                plan["plan_id"],
                {"expected_revision": plan["revision"]},
            )
            generation = generation_payload["generation"]
            engine_output = generation["engine_output"]
            assert engine_output["status"] == "generated"
            assert engine_output["synthetic"] is True
            assert engine_output["test_only"] is True
            assert engine_output["sessions"] and engine_output["workouts"]
            assert generation["actionability_assessment"]["actionable"] is False
            assert generation["version_number"] == 1
            assert generation["engine_input"]["resolved_slots"]
            assert generation["engine_input"]["resolved_slots"][0]["session_key"]
            restored = service.get_saved_plan(plan["plan_id"])
            assert restored["latest_generation"]["generation_id"] == generation["generation_id"]
            # Exercise the offline Karoo mapping without any network or OAuth.
            from trainair_karoo_export import build_karoo_export_review
            from trainair_plans import _confirmed_placements
            restored_full = service.get_plan_version(plan["plan_id"], plan["current_version_number"])
            workout = engine_output["workouts"][0]
            review = build_karoo_export_review(
                plan=restored["plan"],
                version=restored_full["version"],
                generation=restored["latest_generation"],
                workout_id=workout["workout_id"],
                confirmed_placements=_confirmed_placements(restored_full["version"]["scheduling_result"]),
            )
            assert review["converted_steps"][0]["type"] == "steady"
            assert review["provenance"] == {"draft": True, "synthetic": True, "test_only": True}
            assert store.list_karoo_workout_exports(plan["plan_id"], restored["current_version"]["version_id"]) == []
        finally:
            store.close()


def main() -> int:
    _verify_installed_imports()
    planning_request = _verify_resources()
    migration_versions = _verify_migrations()
    _verify_saved_plan_generation(planning_request)
    print(
        "clean-wheel smoke passed: "
        f"{len(APPLICATION_MODULES)} modules, resources, migrations "
        f"{migration_versions[0]:03d}-{migration_versions[-1]:03d}, saved-plan generation "
        f"(python {sys.version.split()[0]})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

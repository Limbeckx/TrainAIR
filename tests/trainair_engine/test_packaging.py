"""Packaging/resource declarations that must not drift from source files."""

from __future__ import annotations

from pathlib import Path
import tomllib

import pytest

import trainair_resources
from trainair_contracts import CONTRACTS, make_contract_validators, make_rule_set_validator
from trainair_rules import load_bundled_rule_set
from trainair_storage import resolve_db_path

ROOT = Path(__file__).resolve().parents[2]


def test_pyproject_lists_every_top_level_application_module():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = set(data["tool"]["setuptools"]["py-modules"])
    on_disk = {path.stem for path in (ROOT / "src").glob("trainair_*.py")}
    assert declared == on_disk


def test_resource_mapping_covers_every_checked_in_contract_rule_fixture_and_migration():
    expected = {
        "contracts": sorted(
            f"contracts/{path.relative_to(ROOT / 'docs/contracts').as_posix()}"
            for path in (ROOT / "docs/contracts").rglob("*.json")
            if path.is_file()
        ),
        "rules": sorted(
            f"rules/{path.relative_to(ROOT / 'docs/engine/rules').as_posix()}"
            for path in (ROOT / "docs/engine/rules").rglob("*.json")
            if path.is_file()
        ),
        "fixtures": sorted(
            f"fixtures/{path.relative_to(ROOT / 'docs/engine/fixtures').as_posix()}"
            for path in (ROOT / "docs/engine/fixtures").rglob("*.json")
            if path.is_file()
        ),
        "migrations": sorted(
            f"migrations/{path.name}" for path in (ROOT / "migrations").glob("*.sql") if path.is_file()
        ),
    }
    for prefix, paths in expected.items():
        suffix = ".sql" if prefix == "migrations" else ".json"
        assert trainair_resources.list_files(prefix, suffix) == paths


def test_all_contracts_and_default_rule_fixture_load_through_resource_loader():
    validators = make_contract_validators()
    assert set(validators) == set(CONTRACTS)
    make_rule_set_validator()
    rule_set = load_bundled_rule_set()
    assert rule_set["validation_status"] == "test_only_complete"


def test_resource_loader_rejects_traversal_and_lists_only_data_resources():
    assert trainair_resources.list_files()
    assert all(name.endswith((".json", ".sql")) for name in trainair_resources.list_files())
    for invalid in (
        "../outside",
        "contracts/../../outside",
        "/etc/passwd",
        "contracts\\..\\outside",
        "C:/outside",
        "contracts/C:outside",
        "",
    ):
        with pytest.raises(ValueError):
            trainair_resources.read_text(invalid)
    for invalid in ("..", "../migrations", "contracts/../migrations", "migrations/"):
        with pytest.raises(ValueError):
            trainair_resources.list_files(invalid)


def test_default_db_path_resolves_relative_to_current_working_directory(tmp_path, monkeypatch):
    monkeypatch.delenv("TRAINAIR_DB_PATH", raising=False)
    monkeypatch.chdir(tmp_path)
    assert resolve_db_path() == str((tmp_path / "var" / "trainair.sqlite3").resolve())

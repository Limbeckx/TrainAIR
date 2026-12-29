"""Packaging/resource declarations that must not drift from source files."""

from __future__ import annotations

from pathlib import Path
import tomllib

import trainair_resources
from trainair_contracts import CONTRACTS, make_contract_validators, make_rule_set_validator
from trainair_rules import load_bundled_rule_set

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

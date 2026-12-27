"""Boundary tests for the contract revisions and architecture.

The old output contract required a plan ID even for blocked results. This PR
proposes a minimal revision so blocked results omit plan identity and sessions.
"""

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src" / "trainair_engine"
FORBIDDEN = {
    "requests", "urllib", "httpx", "socket", "sqlite3", "sqlalchemy", "django",
    "flask", "fastapi", "strava", "karoo", "fitparse", "zwo",
}


def test_core_has_no_network_database_or_integration_imports():
    offenders = []
    for path in CORE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                offenders.extend((path.name, alias.name) for alias in node.names if alias.name.split(".")[0] in FORBIDDEN)
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in FORBIDDEN:
                    offenders.append((path.name, node.module))
    assert offenders == []


def test_core_has_no_wall_clock_or_random_uuid_calls():
    offenders = []
    for path in CORE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in {"now", "today", "uuid4", "random", "urandom"}:
                offenders.append((path.name, node.attr))
    assert offenders == []


def test_core_does_not_import_filesystem_or_network_modules():
    for path in CORE.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "open(" not in text
        assert "Path(" not in text
        assert "requests." not in text
        assert "urlopen" not in text


def test_architecture_document_declares_dependency_direction():
    readme = (ROOT / "docs" / "engine" / "README.md").read_text(encoding="utf-8")
    assert (
        "UI/onboarding submission -> trainair_onboarding adapter -> ValidatedEngine -> "
        "engine core -> ports -> in-memory synthetic adapter"
    ) in readme
    assert "No network, database, UI, Strava, Karoo, or authentication dependency" in readme
    assert "trainair_onboarding" in readme


def test_all_engine_fixtures_are_marked_synthetic():
    paths = list((ROOT / "docs" / "engine" / "rules" / "test-fixtures").glob("*.json"))
    assert paths
    for path in paths:
        value = json.loads(path.read_text(encoding="utf-8"))
        assert value.get("synthetic") is True, path
        assert value.get("validation_status", "").startswith("test_only"), path


def test_production_draft_is_not_activatable():
    draft = json.loads((ROOT / "docs" / "engine" / "rules" / "raise-ftp-8w.draft.json").read_text(encoding="utf-8"))
    assert draft["validation_status"] == "draft_unresolved"
    assert draft["rules"]["prototype"]["activation"] == "blocked"
    assert draft["rules"]["prototype"]["required_numeric_rules"]


def test_stub_register_covers_every_executable_stub():
    register = (ROOT / "docs" / "engine" / "STUB_REGISTRY.md").read_text(encoding="utf-8")
    for required in ("purpose", "location", "limitations", "intended replacement", "owner", "review cadence", "removal criteria"):
        assert required in register.lower()
    assert "InMemorySyntheticStore" in register
    assert "placeholder assessment" in register.lower()


def test_output_contract_revision_is_explicit():
    schema = json.loads((ROOT / "docs" / "contracts" / "engine-output.schema.json").read_text())
    assert schema["x-revision"] == "blocked-result-support"
    assert schema["x-status"] == "proposed"
    assert any("Blocked" in item for item in schema["x-open-points"])
    assert "plan_id" not in schema["required"]
    assert "input_hash" in schema["required"]


def test_rule_set_contract_requires_open_point_register():
    schema = json.loads((ROOT / "docs" / "contracts" / "engine-rule-set.schema.json").read_text())
    assert "open_points" in schema["required"]
    assert schema["properties"]["open_points"]["type"] == "array"
    assert "minItems" not in schema["properties"]["open_points"]
    draft_rule = next(
        rule for rule in schema["allOf"]
        if rule.get("if", {}).get("properties", {}).get("validation_status", {}).get("const") == "draft_unresolved"
    )
    assert draft_rule["then"]["properties"]["open_points"]["minItems"] == 1
    assert schema["x-revision"] == "engine-foundation-metadata"


def test_input_contract_supports_ftp_provenance_without_critical_power_substitution():
    schema = json.loads((ROOT / "docs" / "contracts" / "engine-input.schema.json").read_text())
    metrics = schema["properties"]["fitness_metrics"]["properties"]
    assert {"ftp_watts", "ftp_source", "ftp_method", "ftp_date"} <= set(metrics)
    assert "critical_power" not in metrics


def test_package_root_does_not_export_unvalidated_generate_plan():
    import trainair_engine

    assert not hasattr(trainair_engine, "generate_plan")
    assert hasattr(trainair_engine, "generate_plan_core")

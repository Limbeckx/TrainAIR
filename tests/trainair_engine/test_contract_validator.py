import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def contract_validator():
    contracts = [
        "goal", "engine-input", "engine-output", "training-session",
        "structured-workout", "rider-feedback", "plan-change-proposal",
    ]
    resources = []
    for name in contracts:
        schema = json.loads((ROOT / "docs" / "contracts" / f"{name}.schema.json").read_text())
        resources.append((schema["$id"], Resource.from_contents(schema)))
    registry = Registry().with_resources(resources)
    return {
        name: Draft202012Validator(
            json.loads((ROOT / "docs" / "contracts" / f"{name}.schema.json").read_text()),
            registry=registry,
            format_checker=FormatChecker(),
        )
        for name in contracts
    }

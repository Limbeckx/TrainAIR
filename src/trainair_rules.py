"""Load and validate JSON rule files at the application boundary.

The pure engine never reads files. This adapter validates the stored document,
including its declared content hash, and never silently repairs a rule file.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from trainair_engine.canonical import canonical_hash
from trainair_engine.rules import RuleSetError, validate_rule_set

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = ROOT / "docs" / "engine" / "rules" / "rule-set.schema.json"


def _schema_error(errors) -> str:
    return "; ".join(f"{list(error.absolute_path)}: {error.message}" for error in errors)


def load_rule_set(path: str | Path, *, schema_path: str | Path | None = None) -> dict[str, Any]:
    """Load a rule file only when its schema and stored canonical hash are valid."""
    source = Path(path)
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuleSetError(f"unable to load rule set {source}: {error}") from error
    if not isinstance(value, dict):
        raise RuleSetError("rule set must be a JSON object")

    stored_hash = value.get("content_hash")
    if not isinstance(stored_hash, str) or not stored_hash:
        raise RuleSetError("rule set is missing stored content_hash", "INVALID_CONTENT_HASH")
    expected_hash = canonical_hash(value)
    if stored_hash != expected_hash:
        raise RuleSetError(
            f"stored content_hash does not match canonical rule content: stored {stored_hash}, expected {expected_hash}",
            "INVALID_CONTENT_HASH",
        )

    schema_file = Path(schema_path) if schema_path is not None else DEFAULT_SCHEMA
    try:
        schema = json.loads(schema_file.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
    except (OSError, json.JSONDecodeError) as error:
        raise RuleSetError(f"unable to load rule-set schema {schema_file}: {error}") from error
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(value), key=lambda error: list(error.absolute_path))
    if errors:
        raise RuleSetError(f"rule set failed rule-set.schema.json validation: {_schema_error(errors)}")

    return validate_rule_set(value)

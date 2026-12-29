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
from trainair_resources import read_json, read_text


def _schema_error(errors) -> str:
    return "; ".join(f"{list(error.absolute_path)}: {error.message}" for error in errors)


def _load_schema(schema_path: str | Path | None) -> dict[str, Any]:
    if schema_path is None:
        try:
            schema = read_json("rules/rule-set.schema.json")
        except (OSError, json.JSONDecodeError) as error:
            raise RuleSetError(f"unable to load rule-set schema rules/rule-set.schema.json: {error}") from error
    else:
        schema_file = Path(schema_path)
        try:
            schema = json.loads(schema_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuleSetError(f"unable to load rule-set schema {schema_file}: {error}") from error
    try:
        Draft202012Validator.check_schema(schema)
    except Exception as error:
        raise RuleSetError(f"unable to load rule-set schema: {error}") from error
    return schema


def _validate_rule_text(text: str, source_label: str, *, schema_path: str | Path | None = None) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        raise RuleSetError(f"unable to load rule set {source_label}: {error}") from error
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

    schema = _load_schema(schema_path)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(value), key=lambda error: list(error.absolute_path))
    if errors:
        raise RuleSetError(f"rule set failed rule-set.schema.json validation: {_schema_error(errors)}")

    return validate_rule_set(value)


def load_rule_set(path: str | Path, *, schema_path: str | Path | None = None) -> dict[str, Any]:
    """Load a rule file only when its schema and stored canonical hash are valid."""
    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as error:
        raise RuleSetError(f"unable to load rule set {source}: {error}") from error
    return _validate_rule_text(text, str(source), schema_path=schema_path)


def load_bundled_rule_set(
    resource_path: str = "rules/test-fixtures/raise-ftp-8w.complete.test-only.json",
    *,
    schema_path: str | Path | None = None,
) -> dict[str, Any]:
    """Load a rule document shipped with the installed package."""
    try:
        text = read_text(resource_path)
    except OSError as error:
        raise RuleSetError(f"unable to load rule set {resource_path}: {error}") from error
    return _validate_rule_text(text, resource_path, schema_path=schema_path)

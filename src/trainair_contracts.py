"""Application-boundary JSON Schema validators and validated engine facade.

This module is intentionally outside ``trainair_engine`` so the pure core has no
filesystem dependency. It loads contracts from the repository and returns
validator callables suitable for ``generate_plan``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from trainair_engine.engine import generate_plan as _generate_core_plan
from trainair_engine.models import InputContractError
from trainair_engine.rules import RuleSetError, validate_rule_set
from trainair_resources import read_json

CONTRACTS = (
    "onboarding-submission", "goal", "engine-input", "engine-output", "engine-rule-set",
    "training-session", "structured-workout", "rider-feedback", "plan-change-proposal",
    "planning-request", "scheduling-result", "saved-plan", "plan-version", "session-feedback",
)


def _read_contract_schema(name: str, root: Path | None) -> dict[str, Any]:
    if root is not None:
        return json.loads((Path(root) / "docs" / "contracts" / f"{name}.schema.json").read_text(encoding="utf-8"))
    return read_json(f"contracts/{name}.schema.json")


def make_contract_validators(root: Path | None = None) -> dict[str, Draft202012Validator]:
    """Build validators with an in-memory registry for local schema references."""
    resources = []
    schemas = {}
    for name in CONTRACTS:
        schema = _read_contract_schema(name, root)
        schemas[name] = schema
        resources.append((schema["$id"], Resource.from_contents(schema)))
    registry = Registry().with_resources(resources)
    return {
        name: Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
        for name, schema in schemas.items()
    }


def make_rule_set_validator(root: Path | None = None) -> Draft202012Validator:
    """Build the validator for the checked-in rule-file schema."""
    if root is not None:
        schema = json.loads((Path(root) / "docs" / "engine" / "rules" / "rule-set.schema.json").read_text(encoding="utf-8"))
    else:
        schema = read_json("rules/rule-set.schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validator_callable(validator: Draft202012Validator) -> Callable[[dict[str, Any]], Any]:
    """Adapt a Draft 2020-12 validator to the pure core's callable boundary."""
    def validate(value: dict[str, Any]) -> bool:
        return validator.is_valid(value)
    return validate


def _error_messages(validator: Any, value: Any) -> list[str]:
    """Return schema errors from either a Draft validator or a callable adapter."""
    if hasattr(validator, "iter_errors"):
        errors = validator.iter_errors(value)
        return [f"{list(error.absolute_path)}: {error.message}" for error in errors]
    result = validator(value)
    if hasattr(result, "iter_errors"):
        errors = result.iter_errors(value)
        return [f"{list(error.absolute_path)}: {error.message}" for error in errors]
    if result is False:
        return ["validator rejected the value"]
    if result is True or result is None:
        return []
    if isinstance(result, (list, tuple)):
        return [str(error) for error in result]
    return []


def _require_valid(validator: Any, value: Any, label: str, error_type: type[ValueError]) -> None:
    messages = _error_messages(validator, value)
    if messages:
        raise error_type(f"{label} failed contract validation: {'; '.join(messages)}")


class ValidatedEngine:
    """Public application entry point with mandatory JSON Schema validation.

    The pure ``trainair_engine.engine.generate_plan`` remains I/O-free. This
    facade validates input and rules before calling it, then validates every
    result before returning it to the caller. Validators may be Draft validator
    objects or the boolean callables returned by :func:`validator_callable`.
    """

    def __init__(
        self,
        root: Path | None = None,
        *,
        validators: dict[str, Any] | None = None,
        rule_set_validator: Any | None = None,
    ):
        base = None if root is None else Path(root)
        self._validators = validators if validators is not None else make_contract_validators(base)
        self._rule_set_validator = rule_set_validator if rule_set_validator is not None else make_rule_set_validator(base)
        missing = {"engine-input", "engine-output", "engine-rule-set"} - set(self._validators)
        if missing:
            raise ValueError(f"missing contract validators: {sorted(missing)}")

    def generate_plan(self, engine_input: dict[str, Any], rule_set: dict[str, Any]) -> dict[str, Any]:
        _require_valid(self._validators["engine-input"], engine_input, "engine input", InputContractError)
        # Structural validation gives callers a controlled RuleSetError even
        # when a malformed value would otherwise cause a Python attribute error.
        validate_rule_set(rule_set)
        _require_valid(self._rule_set_validator, rule_set, "rule set", RuleSetError)
        _require_valid(self._validators["engine-rule-set"], rule_set, "rule set envelope", RuleSetError)
        result = _generate_core_plan(engine_input, rule_set)
        _require_valid(self._validators["engine-output"], result, "engine output", InputContractError)
        return result


def generate_validated_plan(engine_input: dict[str, Any], rule_set: dict[str, Any]) -> dict[str, Any]:
    """Convenience function for the validated application boundary."""
    return ValidatedEngine().generate_plan(engine_input, rule_set)


# Public application entry point: always use the schema-validating facade.
generate_plan = generate_validated_plan


def make_validated_plan_change_proposal(
    feedback: dict[str, Any],
    approved_plan: dict[str, Any],
    *,
    proposal_id: str,
    created_at: str,
    validators: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate existing feedback/proposal contracts at the application edge."""
    from trainair_engine.adaptation import make_pending_plan_change_proposal

    available = validators if validators is not None else make_contract_validators()
    _require_valid(available["rider-feedback"], feedback, "rider feedback", InputContractError)
    proposal = make_pending_plan_change_proposal(
        feedback,
        approved_plan,
        proposal_id=proposal_id,
        created_at=created_at,
    )
    _require_valid(available["plan-change-proposal"], proposal, "plan-change proposal", InputContractError)
    return proposal

"""Device-independent KarooMCP workout export adapter and review mapping.

This module is outside the pure engine. It maps one reviewed generated draft
workout to the exact MCP workout payload supported by KarooMCP (snapshot:
Limbeckx/KarooMCP main 01444a1c62c6318c9d19a8f9abcafe165a38ee4321235a53123da57cea9e8f55),
and calls only three MCP tools through the official Python MCP Streamable HTTP
client:

- hammerhead_auth_status
- hammerhead_authorization_url
- hammerhead_create_workout

Configuration comes only from server-side environment variables:
TRAINAIR_KAROO_MCP_URL and TRAINAIR_KAROO_MCP_API_KEY. The bearer key is never
included in repr/errors/responses/logs.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
from datetime import date
import json
import math
import os
import re
from typing import Any, AsyncIterator, Callable
from urllib.parse import urlsplit

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from trainair_engine.canonical import canonical_hash

DEFAULT_TIMEOUT_SECONDS = 15.0
KAROO_AUTHOR = "TrainAIR local prototype"
KAROO_TOOL_NAMES = frozenset({
    "hammerhead_auth_status",
    "hammerhead_authorization_url",
    "hammerhead_create_workout",
})
KAROO_EXCLUDED_TOOLS = frozenset({
    "hammerhead_update_workout",
    "hammerhead_delete_workout",
})
_INVALID_XML_CHAR = re.compile(r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]")
_MAX_FIT_DURATION_SECONDS = 4_294_967
_MAX_KAROO_POWER = 3.0
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class KarooExportError(ValueError):
    """Typed Karoo export error with an HTTP-friendly code and safe message."""

    __test__ = False

    def __init__(
        self,
        message: str,
        *,
        code: str,
        status_code: int = 422,
        diagnostics: list[dict[str, Any]] | None = None,
        outcome_unknown: bool = False,
    ):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.diagnostics = diagnostics or [{"code": code, "message": message}]
        self.outcome_unknown = outcome_unknown


class KarooMappingError(KarooExportError):
    __test__ = False


class KarooConfigurationError(KarooExportError):
    __test__ = False


class KarooNotConfiguredError(KarooConfigurationError):
    __test__ = False


class KarooMCPError(KarooExportError):
    __test__ = False


class KarooProviderError(KarooMCPError):
    __test__ = False


class KarooOutcomeUnknown(KarooMCPError):
    __test__ = False


def _mapping_error(code: str, message: str, *, status_code: int = 422) -> KarooMappingError:
    return KarooMappingError(message, code=code, status_code=status_code)


def _require_dict(value: Any, code: str, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise _mapping_error(code, f"{label} must be an object.")
    return value


def _require_text(value: Any, code: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _mapping_error(code, f"{label} must be a non-empty string.")
    if _INVALID_XML_CHAR.search(value):
        raise _mapping_error(code, f"{label} contains characters not allowed in XML/FIT workout text.")
    return value


def _require_positive_int(value: Any, code: str, label: str, *, maximum: int | None = None) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise _mapping_error(code, f"{label} must be a positive integer.")
    if maximum is not None and value > maximum:
        raise _mapping_error(code, f"{label} exceeds the KarooMCP/FIT maximum.")
    return value


def _require_iso_date(value: Any) -> str:
    if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
        raise _mapping_error("KAROO_PLANNED_DATE_INVALID", "Linked session scheduled_date must be an ISO YYYY-MM-DD date.")
    try:
        date.fromisoformat(value)
    except ValueError as error:
        raise _mapping_error("KAROO_PLANNED_DATE_INVALID", "Linked session scheduled_date must be a valid date.") from error
    return value


def _map_source_steps(workout: dict[str, Any]) -> list[dict[str, Any]]:
    steps = workout.get("steps")
    if not isinstance(steps, list) or not steps:
        raise _mapping_error("KAROO_STEPS_MISSING", "Generated workout must contain at least one step.")
    mapped: list[dict[str, Any]] = []
    for index, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            raise _mapping_error("UNSUPPORTED_WORKOUT_STEP", f"Workout step {index} must be an object.")
        extra_fields = set(step) - {"order", "step_type", "duration_seconds", "target"}
        if extra_fields:
            raise _mapping_error(
                "UNSUPPORTED_WORKOUT_STEP",
                f"Workout step {index} contains unsupported fields: {sorted(extra_fields)}.",
            )
        if step.get("step_type") != "synthetic_steady":
            raise _mapping_error(
                "UNSUPPORTED_STEP_TYPE",
                f"Workout step {index} has unsupported step_type; only synthetic_steady is supported.",
            )
        order = _require_positive_int(step.get("order"), "UNSUPPORTED_WORKOUT_STEP", f"Workout step {index} order")
        if order != index:
            raise _mapping_error(
                "UNSUPPORTED_WORKOUT_STEP",
                "Workout steps must have sequential order values starting at 1.",
            )
        duration = _require_positive_int(
            step.get("duration_seconds"),
            "MISSING_DURATION",
            f"Workout step {index} duration_seconds",
            maximum=_MAX_FIT_DURATION_SECONDS,
        )
        target = step.get("target")
        if not isinstance(target, dict) or set(target) != {"power_ftp_fraction"}:
            raise _mapping_error(
                "UNSUPPORTED_TARGET",
                f"Workout step {index} target must contain only power_ftp_fraction.",
            )
        fraction = target["power_ftp_fraction"]
        if isinstance(fraction, bool) or not isinstance(fraction, (int, float)):
            raise _mapping_error(
                "UNSUPPORTED_TARGET",
                f"Workout step {index} power_ftp_fraction must be a finite number.",
            )
        try:
            numeric_fraction = float(fraction)
        except (OverflowError, ValueError) as error:
            raise _mapping_error(
                "UNSUPPORTED_TARGET",
                f"Workout step {index} power_ftp_fraction must be a finite number.",
            ) from error
        if not math.isfinite(numeric_fraction) or numeric_fraction < 0 or numeric_fraction > _MAX_KAROO_POWER:
            raise _mapping_error(
                "UNSUPPORTED_TARGET",
                f"Workout step {index} power_ftp_fraction is outside the KarooMCP supported range.",
            )
        # Preserve the exact numeric value; never round or substitute a midpoint.
        mapped.append({
            "type": "steady",
            "duration_seconds": duration,
            "power": fraction,
        })
    return mapped


def _lookup_unique_by_id(items: Any, identity: Any, code: str, label: str) -> dict[str, Any]:
    if not isinstance(items, list):
        raise _mapping_error(code, f"Generated {label} list is missing or malformed.")
    matches = [item for item in items if isinstance(item, dict) and item.get("workout_id") == identity]
    if len(matches) != 1:
        raise _mapping_error(code, f"Workout must link to exactly one {label} (found {len(matches)}).")
    return matches[0]


def _check_text_limits(value: str, *, label: str, max_chars: int | None = None) -> str:
    if max_chars is not None and len(value) > max_chars:
        raise _mapping_error("KAROO_TEXT_TOO_LONG", f"{label} exceeds the KarooMCP character limit.")
    if len(value.encode("utf-8")) + 1 > 255:
        raise _mapping_error("KAROO_TEXT_TOO_LONG", f"{label} exceeds the FIT UTF-8 text limit.")
    if _INVALID_XML_CHAR.search(value):
        raise _mapping_error("KAROO_TEXT_INVALID", f"{label} contains characters not allowed in XML/FIT text.")
    return value


def build_karoo_export_review(
    *,
    plan: dict[str, Any],
    version: dict[str, Any],
    generation: dict[str, Any],
    workout_id: str,
    confirmed_placements: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build the exact server-derived KarooMCP payload and review metadata.

    Pure validation/mapping; performs no network I/O. Raises KarooMappingError
    before any network call for unsupported workouts, targets, durations,
    provenance, identity relationships or confirmation state.
    """
    plan = _require_dict(plan, "PLAN_INVALID", "plan")
    version = _require_dict(version, "PLAN_VERSION_INVALID", "plan version")
    generation = _require_dict(generation, "GENERATION_INVALID", "generation")
    if not isinstance(workout_id, str) or not workout_id.strip():
        raise _mapping_error("WORKOUT_ID_INVALID", "workout_id must be a non-empty string.")
    rider_id = plan.get("rider_id")
    if not isinstance(rider_id, str) or not rider_id:
        raise _mapping_error("PLAN_INVALID", "plan rider_id is missing.")
    for label, value in (
        ("plan version", version),
        ("generation", generation),
    ):
        if value.get("rider_id") != rider_id:
            raise _mapping_error("CROSS_RIDER_ACCESS", f"{label} belongs to a different rider.", status_code=403)
    if version.get("plan_id") != plan.get("plan_id"):
        raise _mapping_error("PLAN_REFERENCE_MISMATCH", "Plan version does not belong to this plan.")
    if (
        generation.get("plan_id") != plan.get("plan_id")
        or generation.get("version_id") != version.get("version_id")
        or generation.get("version_number") != version.get("version_number")
    ):
        raise _mapping_error("PLAN_REFERENCE_MISMATCH", "Generation does not match the current plan version.")
    output = _require_dict(generation.get("engine_output"), "GENERATION_INVALID", "generation engine_output")
    if output.get("status") != "generated":
        raise _mapping_error("GENERATION_NOT_GENERATED", "Only a generated draft can be exported.")
    if output.get("synthetic") is not True or output.get("test_only") is not True:
        raise _mapping_error("DRAFT_PROVENANCE_MISSING", "Generated draft must preserve synthetic/test-only provenance.")
    assessment = generation.get("actionability_assessment")
    if not isinstance(assessment, dict) or assessment.get("actionable") is not False:
        raise _mapping_error("DRAFT_NOT_NON_ACTIONABLE", "Generated draft must remain non-actionable.")
    session = _lookup_unique_by_id(output.get("sessions"), workout_id, "AMBIGUOUS_SESSION_WORKOUT_LINK", "session")
    workout = _lookup_unique_by_id(output.get("workouts"), workout_id, "AMBIGUOUS_SESSION_WORKOUT_LINK", "workout")
    if session.get("workout_id") != workout_id or workout.get("workout_id") != workout_id:
        raise _mapping_error("AMBIGUOUS_SESSION_WORKOUT_LINK", "Session/workout identity link is inconsistent.")
    if session.get("rider_id") != rider_id or workout.get("rider_id") != rider_id:
        raise _mapping_error("CROSS_RIDER_ACCESS", "Session/workout belongs to a different rider.", status_code=403)
    if (
        session.get("synthetic") is not True
        or session.get("test_only") is not True
        or workout.get("synthetic") is not True
        or workout.get("test_only") is not True
    ):
        raise _mapping_error("DRAFT_PROVENANCE_MISSING", "Session/workout synthetic test-only provenance is missing.")
    session_key = _require_text(session.get("session_key"), "WORKOUT_SESSION_LINK_INVALID", "session_key")
    session_id = _require_text(session.get("session_id"), "WORKOUT_SESSION_LINK_INVALID", "session_id")
    planned_date = _require_iso_date(session.get("scheduled_date"))
    duration_minutes = _require_positive_int(
        session.get("duration_minutes"), "WORKOUT_SESSION_LINK_INVALID", "session duration_minutes"
    )
    steps = _map_source_steps(workout)
    if sum(step["duration_seconds"] for step in steps) != duration_minutes * 60:
        raise _mapping_error(
            "DURATION_MISMATCH",
            "Generated workout step durations do not match the linked session duration.",
        )

    # Confirm the session is a currently confirmed placement and that the
    # generation's resolved slot matches that placement, not a stale/other row.
    placements = [
        item for item in (confirmed_placements or [])
        if isinstance(item, dict) and item.get("session_key") == session_key
    ]
    if len(placements) != 1:
        raise _mapping_error("SESSION_NOT_CONFIRMED", "Workout session is not a single confirmed placement.")
    placement = placements[0]
    placement_alternative_id = placement.get("alternative_id")
    placement_slot_id = placement.get("slot_id")
    if (placement_alternative_id is None) == (placement_slot_id is None):
        raise _mapping_error("WORKOUT_SESSION_LINK_INVALID", "Confirmed placement identity is ambiguous.")
    scheduling_result = version.get("scheduling_result")
    if not isinstance(scheduling_result, dict):
        raise _mapping_error("WORKOUT_SESSION_LINK_INVALID", "Plan version scheduling result is malformed.")
    placement_details = []
    for key in ("planned_slots", "placement_alternatives"):
        rows = scheduling_result.get(key) or []
        if not isinstance(rows, list):
            continue
        for detail in rows:
            if not isinstance(detail, dict) or detail.get("session_key") != session_key:
                continue
            if placement_alternative_id is not None and detail.get("alternative_id") == placement_alternative_id:
                placement_details.append(detail)
            elif placement_slot_id is not None and detail.get("slot_id") == placement_slot_id:
                placement_details.append(detail)
    if len(placement_details) > 1:
        raise _mapping_error("AMBIGUOUS_SESSION_WORKOUT_LINK", "Confirmed placement details are ambiguous.")
    if len(placement_details) == 1:
        detail = placement_details[0]
    elif "scheduled_date" in placement and "duration_minutes" in placement:
        detail = placement
    else:
        raise _mapping_error("WORKOUT_SESSION_LINK_INVALID", "Confirmed placement details are missing.")
    if detail.get("scheduled_date") != planned_date:
        raise _mapping_error("WORKOUT_SESSION_LINK_INVALID", "Confirmed placement date does not match the generated session.")
    if detail.get("duration_minutes") != duration_minutes:
        raise _mapping_error("DURATION_MISMATCH", "Confirmed placement duration does not match the generated session.")
    if detail.get("environment") not in (None, session.get("environment")):
        raise _mapping_error("WORKOUT_SESSION_LINK_INVALID", "Confirmed placement environment does not match.")
    input_value = _require_dict(generation.get("engine_input"), "GENERATION_INVALID", "generation engine_input")
    slots = input_value.get("resolved_slots")
    if not isinstance(slots, list):
        raise _mapping_error("GENERATION_INVALID", "Generation is missing resolved_slots.")
    slot_matches = [slot for slot in slots if isinstance(slot, dict) and slot.get("session_key") == session_key]
    if len(slot_matches) != 1:
        raise _mapping_error("AMBIGUOUS_SESSION_WORKOUT_LINK", "Resolved slot link is ambiguous for this session.")
    slot = slot_matches[0]
    if (
        slot.get("scheduled_date") != planned_date
        or slot.get("duration_minutes") != duration_minutes
        or slot.get("environment") != session.get("environment")
    ):
        raise _mapping_error("WORKOUT_SESSION_LINK_INVALID", "Resolved slot does not match the generated session.")
    placement_identity = (
        ("alternative_id", placement_alternative_id)
        if placement_alternative_id is not None
        else ("slot_id", placement_slot_id)
    )
    slot_identity = (
        ("alternative_id", slot.get("alternative_id"))
        if slot.get("alternative_id") is not None
        else ("slot_id", slot.get("slot_id"))
    )
    if (
        placement_identity[0] != slot_identity[0]
        or placement_identity[1] is None
        or placement_identity[1] != slot_identity[1]
        or (slot.get("alternative_id") is not None) == (slot.get("slot_id") is not None)
    ):
        raise _mapping_error("WORKOUT_SESSION_LINK_INVALID", "Resolved slot identity does not match the confirmed placement.")

    source_name = _require_text(workout.get("name"), "KAROO_WORKOUT_NAME_INVALID", "workout name")
    karoo_name = _check_text_limits(
        f"{source_name} [draft/test-only]", label="Karoo workout name", max_chars=200
    )
    karoo_description = _check_text_limits(
        (
            "TrainAIR draft/test-only (synthetic, non-actionable). "
            f"p={plan['plan_id']} v={version['version_number']} g={generation['generation_id']} "
            f"s={session_key} w={workout_id}"
        ),
        label="Karoo workout description",
    )
    karoo_author = _check_text_limits(KAROO_AUTHOR, label="Karoo workout author")
    karoo_workout = {
        "name": karoo_name,
        "description": karoo_description,
        "author": karoo_author,
        "steps": steps,
    }
    provenance = {"draft": True, "synthetic": True, "test_only": True}
    source_hash = canonical_hash({
        "format": "trainair-karoo-workout-export-v1",
        "plan_id": plan["plan_id"],
        "plan_version_id": version["version_id"],
        "plan_version_number": version["version_number"],
        "generation_id": generation["generation_id"],
        "generation_input_hash": generation["input_hash"],
        "session_key": session_key,
        "session_id": session_id,
        "workout_id": workout_id,
        "planned_date": planned_date,
        "provenance": provenance,
        "source_steps": deepcopy(workout["steps"]),
        "karoo_workout": deepcopy(karoo_workout),
    })
    return {
        "plan_id": plan["plan_id"],
        "plan_version_id": version["version_id"],
        "plan_version_number": version["version_number"],
        "generation_id": generation["generation_id"],
        "generation_input_hash": generation["input_hash"],
        "rider_id": rider_id,
        "session_key": session_key,
        "session_id": session_id,
        "workout_id": workout_id,
        "planned_date": planned_date,
        "source_workout_name": source_name,
        "workout_name": karoo_name,
        "workout_description": karoo_description,
        "workout_author": karoo_author,
        "source_steps": deepcopy(workout["steps"]),
        "converted_steps": deepcopy(steps),
        "karoo_workout": deepcopy(karoo_workout),
        "karoo_create_arguments": {
            "workout": deepcopy(karoo_workout),
            "planned_date": planned_date,
            "confirm": True,
        },
        "provenance": deepcopy(provenance),
        "source_hash": source_hash,
    }


class KarooMCPConfig:
    """Validated server-side KarooMCP connection configuration (never logged)."""

    def __init__(self, *, url: str, api_key: str, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS):
        self.url = self._validate_url(url)
        if not isinstance(api_key, str) or not api_key.strip():
            raise KarooConfigurationError(
                "KarooMCP MCP bearer key is not configured; set TRAINAIR_KAROO_MCP_API_KEY.",
                code="KAROO_CONFIG_INVALID",
                status_code=503,
            )
        self._api_key = api_key.strip()
        if not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
            raise KarooConfigurationError("KarooMCP timeout must be a positive number.", code="KAROO_CONFIG_INVALID", status_code=503)
        self.timeout_seconds = float(timeout_seconds)

    @staticmethod
    def _validate_url(url: str) -> str:
        if not isinstance(url, str) or not url.strip():
            raise KarooConfigurationError(
                "KarooMCP URL is not configured; set TRAINAIR_KAROO_MCP_URL.",
                code="KAROO_CONFIG_INVALID",
                status_code=503,
            )
        value = url.strip()
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise KarooConfigurationError(
                "TRAINAIR_KAROO_MCP_URL must be an http(s) URL without credentials, query, or fragment.",
                code="KAROO_CONFIG_INVALID",
                status_code=503,
            )
        return value.rstrip("/")

    @classmethod
    def from_env(cls) -> "KarooMCPConfig":
        url = os.environ.get("TRAINAIR_KAROO_MCP_URL", "")
        key = os.environ.get("TRAINAIR_KAROO_MCP_API_KEY", "")
        if not url.strip() or not key.strip():
            raise KarooConfigurationError(
                "KarooMCP URL and MCP bearer key must both be configured in server-side environment variables.",
                code="KAROO_NOT_CONFIGURED",
                status_code=503,
            )
        return cls(url=url, api_key=key)

    @property
    def api_key(self) -> str:
        return self._api_key

    def __repr__(self) -> str:
        return f"KarooMCPConfig(url={self.url!r}, api_key='***', timeout_seconds={self.timeout_seconds})"

    def __str__(self) -> str:
        return self.__repr__()


class KarooMCPAdapter:
    """Official Python MCP Streamable HTTP adapter for the three supported tools."""

    def __init__(
        self,
        config: KarooMCPConfig | None,
        *,
        configuration_error: KarooConfigurationError | None = None,
        session_factory: Callable[[KarooMCPConfig], Any] | None = None,
    ):
        self.config = config
        self.configuration_error = configuration_error
        self._session_factory = session_factory

    @classmethod
    def from_env(cls) -> "KarooMCPAdapter":
        url = os.environ.get("TRAINAIR_KAROO_MCP_URL", "")
        key = os.environ.get("TRAINAIR_KAROO_MCP_API_KEY", "")
        if not url.strip() and not key.strip():
            return cls(None)
        try:
            return cls(KarooMCPConfig.from_env())
        except KarooConfigurationError as error:
            return cls(None, configuration_error=error)

    @property
    def is_configured(self) -> bool:
        return self.config is not None and self.configuration_error is None

    def _require_configured(self) -> KarooMCPConfig:
        if self.configuration_error is not None:
            raise self.configuration_error
        if self.config is None:
            raise KarooNotConfiguredError(
                "KarooMCP URL and MCP bearer key are not configured in server-side environment variables.",
                code="KAROO_NOT_CONFIGURED",
                status_code=503,
            )
        return self.config

    @asynccontextmanager
    async def _opened_session(self) -> AsyncIterator[Any]:
        config = self._require_configured()
        if self._session_factory is not None:
            async with self._session_factory(config) as session:
                yield session
            return
        headers = {"Authorization": f"Bearer {config.api_key}"}
        async with httpx.AsyncClient(headers=headers, timeout=config.timeout_seconds) as http_client:
            async with streamable_http_client(config.url, http_client=http_client) as (read_stream, write_stream, _):
                async with ClientSession(read_stream, write_stream) as session:
                    yield session

    @staticmethod
    def _get_field(value: Any, name: str, default: Any = None) -> Any:
        if isinstance(value, dict):
            return value.get(name, default)
        return getattr(value, name, default)

    @classmethod
    def _validate_tool_schemas(cls, tools_result: Any) -> None:
        raw_tools = cls._get_field(tools_result, "tools")
        if not isinstance(raw_tools, list):
            raise KarooMCPError(
                "KarooMCP tool discovery returned malformed tools.",
                code="KAROO_TOOL_DISCOVERY_INVALID",
                status_code=502,
            )
        schemas: dict[str, dict[str, Any]] = {}
        for tool in raw_tools:
            name = cls._get_field(tool, "name")
            schema = cls._get_field(tool, "inputSchema", cls._get_field(tool, "input_schema"))
            if not isinstance(name, str) or not isinstance(schema, dict):
                raise KarooMCPError(
                    "KarooMCP tool discovery returned malformed tools.",
                    code="KAROO_TOOL_DISCOVERY_INVALID",
                    status_code=502,
                )
            schemas[name] = schema
        missing = KAROO_TOOL_NAMES - set(schemas)
        if missing:
            raise KarooMCPError(
                "KarooMCP is missing required workout export tools.",
                code="KAROO_TOOL_MISSING",
                status_code=502,
            )
        for name in ("hammerhead_auth_status", "hammerhead_authorization_url"):
            schema = schemas[name]
            if schema.get("type") != "object" or not isinstance(schema.get("properties"), dict):
                raise KarooMCPError(
                    f"KarooMCP tool schema is unsupported: {name}.",
                    code="KAROO_TOOL_SCHEMA_UNSUPPORTED",
                    status_code=502,
                )
        create_schema = schemas["hammerhead_create_workout"]
        properties = create_schema.get("properties")
        required = set(create_schema.get("required") or [])
        if (
            create_schema.get("type") != "object"
            or not isinstance(properties, dict)
            or not {"workout", "planned_date", "confirm"} <= set(properties)
            or not {"workout", "planned_date"} <= required
        ):
            raise KarooMCPError(
                "KarooMCP hammerhead_create_workout schema is unsupported.",
                code="KAROO_TOOL_SCHEMA_UNSUPPORTED",
                status_code=502,
            )
        defs = create_schema.get("$defs")
        if not isinstance(defs, dict) or "Workout" not in defs or "Steady" not in defs:
            raise KarooMCPError(
                "KarooMCP hammerhead_create_workout schema is missing Workout/Steady definitions.",
                code="KAROO_TOOL_SCHEMA_UNSUPPORTED",
                status_code=502,
            )
        workout_schema = defs["Workout"]
        workout_props = workout_schema.get("properties") if isinstance(workout_schema, dict) else None
        workout_required = set(workout_schema.get("required") or []) if isinstance(workout_schema, dict) else set()
        if (
            not isinstance(workout_props, dict)
            or not {"name", "steps"} <= set(workout_props)
            or not {"name", "steps"} <= workout_required
        ):
            raise KarooMCPError(
                "KarooMCP workout schema is unsupported.",
                code="KAROO_TOOL_SCHEMA_UNSUPPORTED",
                status_code=502,
            )
        steps_schema = workout_props.get("steps")
        steps_items = steps_schema.get("items") if isinstance(steps_schema, dict) else None
        steps_refs = {
            item.get("$ref")
            for item in (steps_items.get("oneOf") or [])
            if isinstance(item, dict)
        } if isinstance(steps_items, dict) else set()
        discriminator = steps_items.get("discriminator") if isinstance(steps_items, dict) else None
        discriminator_mapping = discriminator.get("mapping") if isinstance(discriminator, dict) else None
        if (
            not isinstance(steps_schema, dict)
            or steps_schema.get("type") != "array"
            or "#/$defs/Steady" not in steps_refs
            or not isinstance(discriminator_mapping, dict)
            or discriminator_mapping.get("steady") != "#/$defs/Steady"
        ):
            raise KarooMCPError(
                "KarooMCP workout steps schema does not expose the expected steady step mapping.",
                code="KAROO_TOOL_SCHEMA_UNSUPPORTED",
                status_code=502,
            )
        steady_schema = defs["Steady"]
        steady_props = steady_schema.get("properties") if isinstance(steady_schema, dict) else None
        steady_required = set(steady_schema.get("required") or []) if isinstance(steady_schema, dict) else set()
        power_schema = steady_props.get("power") if isinstance(steady_props, dict) else None
        power_allows_number = isinstance(power_schema, dict) and (
            power_schema.get("type") == "number"
            or any(
                isinstance(option, dict) and option.get("type") == "number"
                for option in (power_schema.get("anyOf") or [])
            )
        )
        if (
            not isinstance(steady_props, dict)
            or not {"type", "duration_seconds", "power"} <= set(steady_props)
            or not {"type", "duration_seconds"} <= steady_required
            or steady_props.get("type", {}).get("const") != "steady"
            or steady_props.get("duration_seconds", {}).get("type") != "integer"
            or not power_allows_number
        ):
            raise KarooMCPError(
                "KarooMCP steady step schema is unsupported.",
                code="KAROO_TOOL_SCHEMA_UNSUPPORTED",
                status_code=502,
            )

    @classmethod
    def _malformed_response_error(cls, *, tool_name: str, code: str = "KAROO_MALFORMED_RESPONSE") -> KarooExportError:
        if tool_name == "hammerhead_create_workout":
            return KarooOutcomeUnknown(
                "Outcome unknown. KarooMCP returned a malformed create response; the workout may have been staged. "
                "Check Hammerhead/Karoo before manual reconciliation. No automatic retry was attempted.",
                code=code,
                status_code=502,
                outcome_unknown=True,
            )
        return KarooMCPError(
            "KarooMCP returned a malformed tool response." if tool_name != "hammerhead_auth_status"
            else "KarooMCP returned malformed authorization status.",
            code=code,
            status_code=502,
        )

    @classmethod
    def _extract_payload(cls, result: Any, *, tool_name: str) -> dict[str, Any]:
        is_error = bool(cls._get_field(result, "isError", cls._get_field(result, "is_error", False)))
        content = cls._get_field(result, "content", []) or []
        texts: list[str] = []
        if isinstance(content, list):
            for item in content:
                if cls._get_field(item, "type") == "text":
                    text = cls._get_field(item, "text")
                    if isinstance(text, str):
                        texts.append(text)
        if is_error:
            message = texts[0] if texts else "KarooMCP tool returned an error"
            raise cls._classify_tool_error(tool_name, message)
        structured = cls._get_field(result, "structuredContent", None)
        if structured is not None:
            if not isinstance(structured, dict):
                raise cls._malformed_response_error(tool_name=tool_name)
            return deepcopy(structured)
        if len(content) != 1 or len(texts) != 1:
            raise cls._malformed_response_error(tool_name=tool_name)
        try:
            payload = json.loads(texts[0])
        except (json.JSONDecodeError, RecursionError) as error:
            raise cls._malformed_response_error(tool_name=tool_name) from error
        if not isinstance(payload, dict):
            raise cls._malformed_response_error(tool_name=tool_name)
        return payload

    @staticmethod
    def _classify_tool_error(tool_name: str, message: str) -> KarooExportError:
        lowered = message.lower()
        if tool_name == "hammerhead_create_workout" and (
            "check hammerhead before retrying" in lowered
            or "receipt could not be recorded" in lowered
            or "timeout" in lowered
            or "timed out" in lowered
        ):
            return KarooOutcomeUnknown(
                "Outcome unknown. The workout may have been staged; check Hammerhead/Karoo before manual reconciliation. No automatic retry was attempted.",
                code="KAROO_OUTCOME_UNKNOWN",
                status_code=502,
                outcome_unknown=True,
            )
        if "not authorized" in lowered or "reauthorize" in lowered or "oauth" in lowered:
            return KarooProviderError(
                "Karoo authorization is required before sending a workout.",
                code="KAROO_NOT_AUTHORIZED",
                status_code=502,
            )
        if "mutation refused" in lowered:
            return KarooProviderError(
                "KarooMCP refused the workout mutation.",
                code="KAROO_MUTATION_REFUSED",
                status_code=502,
            )
        return KarooProviderError(
            "KarooMCP reported that the request could not be completed.",
            code="KAROO_PROVIDER_ERROR",
            status_code=502,
        )

    async def _call_tool_async(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self._require_configured()
        if tool_name not in KAROO_TOOL_NAMES:
            raise KarooMCPError(
                "Only the three supported KarooMCP export tools may be called.",
                code="KAROO_TOOL_NOT_ALLOWED",
                status_code=502,
            )
        async with self._opened_session() as session:
            await session.initialize()
            tools = await session.list_tools()
            self._validate_tool_schemas(tools)
            result = await session.call_tool(tool_name, arguments)
            return self._extract_payload(result, tool_name=tool_name)

    def _call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        config = self._require_configured()
        try:
            return asyncio.run(
                asyncio.wait_for(self._call_tool_async(tool_name, arguments), timeout=config.timeout_seconds)
            )
        except KarooExportError:
            raise
        except (asyncio.TimeoutError, TimeoutError):
            if tool_name == "hammerhead_create_workout":
                raise KarooOutcomeUnknown(
                    "Outcome unknown. The KarooMCP create request timed out; the workout may have been staged. "
                    "Check Hammerhead/Karoo before manual reconciliation. No automatic retry was attempted.",
                    code="KAROO_TIMEOUT",
                    status_code=504,
                    outcome_unknown=True,
                ) from None
            raise KarooMCPError(
                "KarooMCP request timed out.",
                code="KAROO_TIMEOUT",
                status_code=504,
            ) from None
        except Exception:  # noqa: BLE001 - sanitize all transport/client errors; drop cause to avoid header/key leakage
            if tool_name == "hammerhead_create_workout":
                raise KarooOutcomeUnknown(
                    "Outcome unknown. KarooMCP could not complete the workout export request; the workout may "
                    "have been staged. Check Hammerhead/Karoo before manual reconciliation. No automatic retry was attempted.",
                    code="KAROO_MCP_ERROR",
                    status_code=502,
                    outcome_unknown=True,
                ) from None
            raise KarooMCPError(
                "KarooMCP could not complete the request.",
                code="KAROO_MCP_ERROR",
                status_code=502,
            ) from None

    def auth_status(self) -> dict[str, Any]:
        payload = self._call_tool("hammerhead_auth_status", {})
        authorized = payload.get("authorized")
        expires_at = payload.get("expires_at")
        if not isinstance(authorized, bool):
            raise KarooMCPError(
                "KarooMCP returned malformed authorization status.",
                code="KAROO_MALFORMED_RESPONSE",
                status_code=502,
            )
        if expires_at is not None:
            if isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)):
                raise KarooMCPError(
                    "KarooMCP returned malformed authorization status.",
                    code="KAROO_MALFORMED_RESPONSE",
                    status_code=502,
                )
            try:
                expiry_value = float(expires_at)
            except (OverflowError, ValueError) as error:
                raise KarooMCPError(
                    "KarooMCP returned malformed authorization status.",
                    code="KAROO_MALFORMED_RESPONSE",
                    status_code=502,
                ) from error
            # Bound to a plausible epoch-seconds range that JavaScript Date can
            # format safely; reject NaN/Infinity/absurd values before returning.
            if not math.isfinite(expiry_value) or expiry_value < 0 or expiry_value > 253_402_300_799:
                raise KarooMCPError(
                    "KarooMCP returned malformed authorization status.",
                    code="KAROO_MALFORMED_RESPONSE",
                    status_code=502,
                )
        return {"configured": True, "authorized": authorized, "expires_at": expires_at}

    def authorization_url(self) -> dict[str, Any]:
        payload = self._call_tool("hammerhead_authorization_url", {})
        authorization_url = payload.get("authorization_url")
        redirect_uri = payload.get("redirect_uri")
        if not isinstance(authorization_url, str) or not isinstance(redirect_uri, str):
            raise KarooMCPError(
                "KarooMCP returned malformed authorization URL data.",
                code="KAROO_MALFORMED_RESPONSE",
                status_code=502,
            )
        auth_parsed = urlsplit(authorization_url)
        redirect_parsed = urlsplit(redirect_uri)
        if (
            auth_parsed.scheme != "https"
            or not auth_parsed.hostname
            or redirect_parsed.scheme not in {"http", "https"}
            or not redirect_parsed.hostname
        ):
            raise KarooMCPError(
                "KarooMCP returned an invalid authorization URL.",
                code="KAROO_MALFORMED_RESPONSE",
                status_code=502,
            )
        return {"configured": True, "authorization_url": authorization_url, "redirect_uri": redirect_uri}

    def create_workout(self, *, workout: dict[str, Any], planned_date: str) -> dict[str, Any]:
        payload = self._call_tool(
            "hammerhead_create_workout",
            {
                "workout": deepcopy(workout),
                "planned_date": planned_date,
                "confirm": True,
            },
        )
        workout_id = payload.get("id")
        if not isinstance(workout_id, str) or not workout_id.strip() or len(workout_id) > 300:
            raise KarooOutcomeUnknown(
                "KarooMCP returned an ambiguous create result without a workout ID. The workout may have been staged; "
                "check Hammerhead/Karoo before manual reconciliation. No automatic retry was attempted.",
                code="KAROO_AMBIGUOUS_RECEIPT",
                status_code=502,
                outcome_unknown=True,
            )
        receipt = deepcopy(payload)
        return {
            "hammerhead_workout_id": workout_id,
            "receipt": receipt,
            "idempotent_replay": bool(payload.get("idempotent_replay") is True),
        }

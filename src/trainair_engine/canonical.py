"""Canonical JSON and content hashing for the pure engine core."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID, uuid5

_ID_NAMESPACE = UUID("6f2e0b3e-7a4f-4c2f-9f7f-2f6f7b7f6f01")


def deterministic_id(kind: str, *parts: Any) -> str:
    """Return the repository's deterministic UUIDv5 for adapter/core identities."""
    return str(uuid5(_ID_NAMESPACE, canonical_hash({"kind": kind, "parts": list(parts)})))


def canonical_bytes(value: Any) -> bytes:
    """Return deterministic UTF-8 JSON with sorted keys and no insignificant whitespace."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def canonical_hash(value: Any) -> str:
    """Return SHA-256 over canonical JSON, excluding the envelope's own hash.

    This working assumption avoids a self-referential hash field. Only the
    top-level ``content_hash`` member is excluded; nested references are content.
    """
    if isinstance(value, dict) and "content_hash" in value:
        value = {key: item for key, item in value.items() if key != "content_hash"}
    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()

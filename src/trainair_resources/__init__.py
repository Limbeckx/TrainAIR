"""Read-only access to JSON contracts, rule fixtures and SQL migrations.

Resources are packaged inside the ``trainair_resources`` package for installed
wheels. Source checkouts use the repository paths as a development fallback.
"""

from __future__ import annotations

from importlib import resources
import json
from pathlib import Path
from typing import Any

_DATA_SUFFIXES = frozenset({".json", ".sql"})
_SOURCE_MAPPING = {
    "contracts": ("docs/contracts", ".json"),
    "rules": ("docs/engine/rules", ".json"),
    "fixtures": ("docs/engine/fixtures", ".json"),
    "migrations": ("migrations", ".sql"),
}


def _path_parts(relative: str, *, allow_empty: bool = False) -> list[str]:
    if not isinstance(relative, str):
        raise ValueError("TrainAIR resource path must be a string")
    if relative == "":
        if allow_empty:
            return []
        raise ValueError("TrainAIR resource path must not be empty")
    if relative.startswith("/") or relative.endswith("/") or "\\" in relative or "\x00" in relative:
        raise ValueError(f"invalid TrainAIR resource path: {relative!r}")
    parts = relative.split("/")
    if any(part in {"", ".", ".."} or ":" in part for part in parts):
        raise ValueError(f"invalid TrainAIR resource path: {relative!r}")
    return parts


def _source_root() -> Path | None:
    candidate = Path(__file__).resolve().parents[2]
    if all((candidate / relative).is_dir() for relative, _ in _SOURCE_MAPPING.values()):
        return candidate
    return None


def _packaged_file(relative: str):
    parts = _path_parts(relative)
    return resources.files(__name__).joinpath(*parts)


def _source_file(relative: str) -> Path | None:
    parts = _path_parts(relative)
    if len(parts) < 2:
        return None
    mapping = _SOURCE_MAPPING.get(parts[0])
    root = _source_root()
    if mapping is None or root is None:
        return None
    return root / mapping[0] / Path(*parts[1:])


def _iter_packaged(prefix: str = "", suffix: str | None = None) -> list[str]:
    parts = _path_parts(prefix, allow_empty=True)
    try:
        base = resources.files(__name__).joinpath(*parts) if parts else resources.files(__name__)
        if not base.is_dir():
            return []
    except (FileNotFoundError, ModuleNotFoundError, NotADirectoryError):
        return []

    found: list[str] = []

    def walk(node, path_parts: list[str]) -> None:
        for child in node.iterdir():
            child_parts = [*path_parts, child.name]
            if child.is_dir():
                walk(child, child_parts)
            elif child.is_file():
                relative = "/".join(child_parts)
                if Path(relative).suffix not in _DATA_SUFFIXES:
                    continue
                if suffix is None or relative.endswith(suffix):
                    found.append(relative)

    walk(base, parts)
    return sorted(found)


def _iter_source(prefix: str = "", suffix: str | None = None) -> list[str]:
    root = _source_root()
    if root is None:
        return []
    normalized_prefix = "/".join(_path_parts(prefix, allow_empty=True))
    found: list[str] = []
    for top, (relative_dir, _) in _SOURCE_MAPPING.items():
        if normalized_prefix and not (
            normalized_prefix == top or normalized_prefix.startswith(top + "/")
        ):
            continue
        base = root / relative_dir
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix not in _DATA_SUFFIXES:
                continue
            relative = f"{top}/{path.relative_to(base).as_posix()}"
            if normalized_prefix and not (
                relative == normalized_prefix or relative.startswith(normalized_prefix + "/")
            ):
                continue
            if suffix is None or relative.endswith(suffix):
                found.append(relative)
    return sorted(set(found))


def list_files(prefix: str = "", suffix: str | None = None) -> list[str]:
    """Return packaged data resource paths, falling back to the source checkout."""
    packaged = _iter_packaged(prefix, suffix)
    if packaged:
        return packaged
    return sorted(set(_iter_source(prefix, suffix)))


def read_text(relative: str) -> str:
    """Read a UTF-8 resource from the installed package or source checkout."""
    try:
        return _packaged_file(relative).read_text(encoding="utf-8")
    except OSError:
        source = _source_file(relative)
        if source is not None and source.is_file():
            return source.read_text(encoding="utf-8")
        raise FileNotFoundError(f"TrainAIR resource not found: {relative}") from None


def read_json(relative: str) -> Any:
    """Load a JSON resource."""
    return json.loads(read_text(relative))

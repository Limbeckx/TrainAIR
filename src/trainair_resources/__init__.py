"""Read-only access to JSON contracts, rule fixtures and SQL migrations.

Resources are packaged inside the ``trainair_resources`` package for installed
wheels. Source checkouts use the repository paths as a development fallback.
"""

from __future__ import annotations

from importlib import resources
import json
from pathlib import Path
from typing import Any

_SOURCE_MAPPING = {
    "contracts": ("docs/contracts", ".json"),
    "rules": ("docs/engine/rules", ".json"),
    "fixtures": ("docs/engine/fixtures", ".json"),
    "migrations": ("migrations", ".sql"),
}


def _source_root() -> Path | None:
    candidate = Path(__file__).resolve().parents[2]
    if all((candidate / relative).is_dir() for relative, _ in _SOURCE_MAPPING.values()):
        return candidate
    return None


def _packaged_file(relative: str):
    parts = [part for part in relative.strip("/").split("/") if part]
    if not parts:
        raise FileNotFoundError("TrainAIR resource path must not be empty")
    return resources.files(__name__).joinpath(*parts)


def _source_file(relative: str) -> Path | None:
    parts = [part for part in relative.strip("/").split("/") if part]
    if len(parts) < 2:
        return None
    mapping = _SOURCE_MAPPING.get(parts[0])
    root = _source_root()
    if mapping is None or root is None:
        return None
    return root / mapping[0] / Path(*parts[1:])


def _iter_packaged(prefix: str = "", suffix: str | None = None) -> list[str]:
    parts = [part for part in prefix.strip("/").split("/") if part]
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
                if suffix is None or relative.endswith(suffix):
                    # The package marker is not a data resource.
                    if relative != "__init__.py":
                        found.append(relative)

    walk(base, parts)
    return sorted(found)


def _iter_source(prefix: str = "", suffix: str | None = None) -> list[str]:
    root = _source_root()
    if root is None:
        return []
    normalized_prefix = prefix.strip("/")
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
            if not path.is_file() or path.suffix not in {".json", ".sql"}:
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
    """Return packaged resource paths, falling back to the source checkout."""
    packaged = _iter_packaged(prefix, suffix)
    if packaged:
        return packaged
    return _iter_source(prefix, suffix)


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

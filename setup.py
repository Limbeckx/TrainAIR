"""Build-time resource staging for wheel/sdist packaging.

The canonical JSON contracts/rules/fixtures and SQL migrations remain in their
repository locations. During a build, copy them into the ``trainair_resources``
package so installed wheels are self-contained without duplicating files in git.
"""

from __future__ import annotations

from pathlib import Path
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py as _build_py

ROOT = Path(__file__).resolve().parent
_RESOURCE_TREES = (
    ("docs/contracts", "contracts", "*.json"),
    ("docs/engine/rules", "rules", "*.json"),
    ("docs/engine/fixtures", "fixtures", "*.json"),
    ("migrations", "migrations", "*.sql"),
)


class BuildPy(_build_py):
    def run(self) -> None:
        super().run()
        resource_target = Path(self.build_lib) / "trainair_resources"
        for source_relative, target_relative, pattern in _RESOURCE_TREES:
            stale_target = resource_target / target_relative
            if stale_target.exists():
                shutil.rmtree(stale_target)
            source_root = ROOT / source_relative
            for source in sorted(source_root.rglob(pattern)):
                if not source.is_file():
                    continue
                destination = resource_target / target_relative / source.relative_to(source_root)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)


setup(cmdclass={"build_py": BuildPy})

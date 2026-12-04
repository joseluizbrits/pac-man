"""Remove caches and build artifacts from the working tree."""

import os
import shutil
from pathlib import Path

SKIPPED = {".venv", ".git"}
CACHES = {"__pycache__", ".mypy_cache", ".pytest_cache"}
ROOT_ONLY = ("build", "dist")


def find_junk(root: Path) -> list[Path]:
    """List cache and egg-info directories under root, ignoring SKIPPED.

    Args:
        root: Directory to search.

    Returns:
        The directories to delete, outermost only.
    """
    found: list[Path] = []
    for current, dirs, _ in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIPPED]
        junk = [d for d in dirs if d in CACHES or d.endswith(".egg-info")]
        found.extend(Path(current) / name for name in junk)
        dirs[:] = [d for d in dirs if d not in junk]
    return found


def clean(root: Path) -> None:
    """Delete every cache and build artifact under root.

    Args:
        root: Project directory.
    """
    targets = find_junk(root) + [root / name for name in ROOT_ONLY]
    for target in targets:
        shutil.rmtree(target, ignore_errors=True)


if __name__ == "__main__":
    clean(Path("."))

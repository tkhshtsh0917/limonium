"""Where the parts of a task lie under a root, and the names a task may be kept under."""

from __future__ import annotations

import re
from pathlib import Path

from .errors import StoredTaskError
from .manifest import Manifest
from .reading import read_manifest

_NAME = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,199}")
_MANIFEST = re.compile(r"\d{20}\.json")


def task_directory(root: Path, name: str) -> Path:
    """Return the directory of the task kept under ``name``.

    Raises:
        StoredTaskError: if ``name`` is not 1 to 200 letters, digits, dots, underscores or hyphens,
            not starting with a dot.
    """
    if not _NAME.fullmatch(name):
        raise StoredTaskError(f"a task cannot be kept under the name {name!r}")

    return root / "tasks" / name


def segment_key(first: int, last: int) -> str:
    """Return where, under the directory of its task, the segment of entries ``first`` to ``last`` lies."""
    return f"log/{first:020}-{last:020}.jsonl"


def manifest_path(directory: Path, generation: int) -> Path:
    """Return the manifest of ``generation`` of the task in ``directory``."""
    return directory / "manifest" / f"{generation:020}.json"


def latest_generation(directory: Path) -> int:
    """Return the latest generation of the task in ``directory``, or 0 if it has none."""
    manifests = directory / "manifest"

    if not manifests.is_dir():
        return 0

    return max((int(path.stem) for path in manifests.iterdir() if _MANIFEST.fullmatch(path.name)), default=0)


def latest_manifest(directory: Path) -> Manifest | None:
    """Return the manifest of the latest generation of the task in ``directory``, or None if it has none.

    Raises:
        StoredTaskError: if that manifest cannot be read.
    """
    generation = latest_generation(directory)

    return None if generation == 0 else manifest_of(directory, generation)


def manifest_of(directory: Path, generation: int) -> Manifest:
    """Return the manifest of ``generation`` of the task in ``directory``.

    Raises:
        StoredTaskError: if there is no such generation, or its manifest cannot be read.
    """
    path = manifest_path(directory, generation)

    if not path.is_file():
        raise StoredTaskError(f"{directory.name!r} has no generation {generation}")

    return read_manifest(path.read_bytes(), str(path))

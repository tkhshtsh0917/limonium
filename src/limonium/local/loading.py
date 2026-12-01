"""Reading a task back from disk, and checking on the way that it agrees with its manifest."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from ..contract import Entry, fold, state_hash
from .blobs import DirectoryBlobStore
from .errors import StoredTaskError
from .layout import latest_manifest, manifest_of, task_directory
from .lines import names_log
from .manifest import Manifest
from .segments import read_log


@dataclass(frozen=True, slots=True)
class SavedTask:
    """A task read back from disk: its log, the store that holds its blobs, and its latest manifest."""

    name: str
    entries: tuple[Entry, ...]
    blobs: DirectoryBlobStore
    manifest: Manifest


def load_task(root: Path | str, name: str, generation: int | None = None) -> SavedTask:
    """Read the task kept under ``name`` below ``root``, as its latest generation or as ``generation``.

    An earlier generation is the task as it was when that generation was written: a prefix of its log.

    The segments must match their sizes and digests, the entries must continue each other and fold
    into the state the manifest names, and every blob the manifest names must be there unchanged.

    Raises:
        StoredTaskError: if no task is kept under ``name``, it has no such generation, or anything does not agree.
        LogInvariantError: if the entries do not form a valid log.
    """
    root = Path(root)
    directory = task_directory(root, name)
    manifest = latest_manifest(directory) if generation is None else manifest_of(directory, generation)

    if manifest is None:
        raise StoredTaskError(f"no task is kept as {name!r} under {root}")

    entries = read_log(directory, manifest)

    _expect(len(entries) == manifest.entries, f"{name!r} holds {len(entries)} entries, not {manifest.entries}")
    _expect(names_log(manifest, entries), f"the log of {name!r} is not the one its manifest names")
    _expect(state_hash(fold(entries)) == manifest.state_hash, f"the log of {name!r} folds into another state")

    store = DirectoryBlobStore(root)

    for blob in manifest.blobs:
        path = store.path(blob)
        _expect(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == blob, f"blob {blob} is damaged")

    return SavedTask(name, entries, store, manifest)


def task_names(root: Path | str) -> list[str]:
    """Return, in order, the names of the tasks kept below ``root``."""
    tasks = Path(root) / "tasks"

    if not tasks.is_dir():
        return []

    return sorted(path.name for path in tasks.iterdir() if latest_manifest(path) is not None)


def _expect(holds: bool, message: str) -> None:
    if not holds:
        raise StoredTaskError(message)

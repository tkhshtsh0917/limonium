"""Reading a task back from a store, and checking on the way that it agrees with its manifest."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from ..contract import Entry, fold, state_hash
from ..ports import BlobNotFound, ObjectStore
from .blobs import DirectoryBlobStore, ObjectBlobStore
from .errors import StoredTaskError
from .layout import latest_manifest, manifest_of
from .lines import names_log
from .manifest import Manifest
from .objects import DirectoryObjectStore
from .segments import read_log

_MANIFEST_KEY = re.compile(r"tasks/([A-Za-z0-9_-][A-Za-z0-9._-]{0,199})/manifest/\d{20}\.json")


@dataclass(frozen=True, slots=True)
class SavedTask:
    """A task read back from a store: its log, the store that holds its blobs, and its manifest."""

    name: str
    entries: tuple[Entry, ...]
    blobs: ObjectBlobStore
    manifest: Manifest


def load_task(root: Path | str, name: str, generation: int | None = None) -> SavedTask:
    """Read the task kept under ``name`` below ``root``, as `load_task_from` reads it from its directory.

    Its blobs are read from a `DirectoryBlobStore` of ``root``.

    Raises:
        StoredTaskError: if no task is kept under ``name``, it has no such generation, or anything does not agree.
        LogInvariantError: if the entries do not form a valid log.
    """
    root = Path(root)

    return _loaded(DirectoryObjectStore(root), DirectoryBlobStore(root), name, generation, f" under {root}")


def load_task_from(store: ObjectStore, name: str, generation: int | None = None) -> SavedTask:
    """Read the task kept under ``name`` in ``store``, as its latest generation or as ``generation``.

    An earlier generation is the task as it was when that generation was written: a prefix of its log.

    The segments must match their sizes and digests, the entries must continue each other and fold
    into the state the manifest names, and every blob the manifest names must be there unchanged.

    Raises:
        StoredTaskError: if no task is kept under ``name``, it has no such generation, or anything does not agree.
        LogInvariantError: if the entries do not form a valid log.
    """
    return _loaded(store, ObjectBlobStore(store), name, generation, "")


def _loaded(store: ObjectStore, blobs: ObjectBlobStore, name: str, generation: int | None, where: str) -> SavedTask:
    manifest = latest_manifest(store, name) if generation is None else manifest_of(store, name, generation)

    if manifest is None:
        raise StoredTaskError(f"no task is kept as {name!r}{where}")

    return checked_task(store, blobs, name, manifest)


def checked_task(store: ObjectStore, blobs: ObjectBlobStore, name: str, manifest: Manifest) -> SavedTask:
    """Read the task kept under ``name`` in ``store`` as ``manifest`` describes it, checking that they agree.

    Raises:
        StoredTaskError: if anything does not agree.
        LogInvariantError: if the entries do not form a valid log.
    """
    entries = read_log(store, name, manifest)

    _expect(len(entries) == manifest.entries, f"{name!r} holds {len(entries)} entries, not {manifest.entries}")
    _expect(names_log(manifest, entries), f"the log of {name!r} is not the one its manifest names")
    _expect(state_hash(fold(entries)) == manifest.state_hash, f"the log of {name!r} folds into another state")

    for blob in manifest.blobs:
        _expect(_intact(blobs, blob), f"blob {blob} is damaged")

    return SavedTask(name, entries, blobs, manifest)


def task_names(root: Path | str) -> list[str]:
    """Return, in order, the names of the tasks kept below ``root``."""
    return task_names_in(DirectoryObjectStore(root))


def task_names_in(store: ObjectStore) -> list[str]:
    """Return, in order, the names of the tasks ``store`` keeps: those with a manifest that reads.

    Raises:
        StoredTaskError: if the latest manifest of a task cannot be read.
    """
    found = {match[1] for key in store.keys("tasks/") if (match := _MANIFEST_KEY.fullmatch(key))}

    return sorted(name for name in found if latest_manifest(store, name) is not None)


def _intact(blobs: ObjectBlobStore, blob: str) -> bool:
    try:
        return hashlib.sha256(blobs.get(blob)).hexdigest() == blob
    except BlobNotFound:
        return False


def _expect(holds: bool, message: str) -> None:
    if not holds:
        raise StoredTaskError(message)

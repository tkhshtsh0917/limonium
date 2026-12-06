"""The open log of a running task: turned into the next segment by a sync, and a sync that stopped finished."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Sequence
from pathlib import Path

from ..contract import Entry, OpValidationError, log_head, parse_entry_line
from .blobs import DirectoryBlobStore
from .durable import sync_directory
from .errors import StoredTaskError
from .generations import commit, next_manifest
from .layout import latest_manifest, segment_key, segment_prefix, task_directory
from .lines import referenced_blobs
from .manifest import Segment
from .objects import DirectoryObjectStore
from .segments import read_log

# The file of a running task that holds the entries after its last segment.
OPEN = "open.jsonl"


def renamed_to_segment(directory: Path, entries: Sequence[Entry], first: int) -> Segment:
    """Rename the open log, which holds ``entries`` from entry ``first`` on, to the next segment, and return it."""
    data = (directory / OPEN).read_bytes()
    key = segment_key(first, entries[-1].seq, hashlib.sha256(data).hexdigest())
    (directory / "log").mkdir(exist_ok=True)
    os.replace(directory / OPEN, directory / key)
    sync_directory(directory / "log")
    sync_directory(directory)

    return _described(directory, key, entries, first)


def adopt_segment(root: Path, name: str) -> None:
    """Write the manifest that names a segment the open log was renamed to, if a sync stopped before it was written.

    Raises:
        StoredTaskError: if the files of the task kept under ``name`` below ``root`` do not show one
            sync that stopped there.
    """
    store, directory = DirectoryObjectStore(root), task_directory(root, name)
    manifest = latest_manifest(store, name)
    named = {segment.key for segment in manifest.segments} if manifest is not None else set()
    orphans = sorted(
        f"log/{path.name}" for path in (directory / "log").glob("*.jsonl") if f"log/{path.name}" not in named
    )

    if not orphans:
        return

    synced = read_log(store, name, manifest) if manifest is not None else ()
    first = len(synced) + 1
    (key,) = orphans if len(orphans) == 1 else (None,)

    if key is None or not key.startswith(segment_prefix(first)) or (directory / OPEN).exists():
        raise StoredTaskError(f"the files of {directory} do not show where its last sync stopped")

    entries = (*synced, *_lines(directory / key, first))
    segment = _described(directory, key, entries, first)
    blobs = DirectoryBlobStore(root)

    commit(store, name, next_manifest(manifest, entries, segment, referenced_blobs(entries, blobs)))


def _described(directory: Path, key: str, entries: Sequence[Entry], first: int) -> Segment:
    """Return the segment ``key``, which holds ``entries`` from entry ``first`` on, as a manifest names it."""
    data = (directory / key).read_bytes()

    return Segment(first, entries[-1].seq, key, len(data), hashlib.sha256(data).hexdigest(), log_head(entries))


def _lines(path: Path, first: int) -> list[Entry]:
    data = path.read_bytes()

    try:
        entries = [parse_entry_line(line) for line in data[:-1].split(b"\n")] if data.endswith(b"\n") else []
    except OpValidationError as error:
        raise StoredTaskError(f"{path} holds a line that is not an entry: {error}") from error

    if not entries or [entry.seq for entry in entries] != list(range(first, first + len(entries))):
        raise StoredTaskError(f"{path} does not hold the entries that follow entry {first - 1}")

    return entries

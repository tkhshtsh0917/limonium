"""The open log of a running task: turned into the next segment by a sync, and a sync that stopped finished."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Sequence
from pathlib import Path

from ..contract import Entry, OpValidationError, log_head, parse_entry_line
from .blobs import DirectoryBlobStore
from .durable import sync_directory, write_atomically
from .errors import StoredTaskError
from .generations import commit, next_manifest
from .layout import latest_manifest, segment_key, segment_prefix, task_directory
from .lines import referenced_blobs
from .manifest import Manifest, Segment
from .objects import DirectoryObjectStore
from .segments import read_log
from .syncmark import SyncMark, read_mark, remove_mark, write_mark

# The file of a running task that holds the entries after its last segment.
OPEN = "open.jsonl"


def renamed_to_segment(directory: Path, entries: Sequence[Entry], first: int, read: int) -> Segment:
    """Rename the open log, which holds ``entries`` from entry ``first`` on, to the next segment, and return it.

    The mark of the sync, after generation ``read``, is on disk before the open log is renamed.
    """
    data = (directory / OPEN).read_bytes()
    key = segment_key(first, entries[-1].seq, hashlib.sha256(data).hexdigest())

    write_mark(directory, SyncMark(read, key))
    (directory / "log").mkdir(exist_ok=True)
    os.replace(directory / OPEN, directory / key)
    sync_directory(directory / "log")
    sync_directory(directory)

    return _described(directory, key, entries, first)


def copied_back(directory: Path, key: str) -> None:
    """Make the bytes of the segment ``key`` the open log again, and return once that is on disk.

    The segment stays where it is: a writer may come to name it in the meantime, and then its
    generation needs it. If none does, it is left unread.
    """
    write_atomically(directory / OPEN, (directory / key).read_bytes())


def adopt_segment(root: Path, name: str) -> None:
    """Finish a sync that stopped after the open log was renamed, before the next generation was written.

    The mark of the sync names the segment. If no generation was written since, the manifest that
    names it is written. If another writer wrote one with the same entries, as a take over does, the
    segment is copied back to the open log, so that the task goes on after it; if that writer wrote
    more entries, the segment is left unread. A task last written in a format that names no epoch was
    synced without marks: there, a segment no manifest names is taken for it, as before.

    Raises:
        StoredTaskError: if the files of the task kept under ``name`` below ``root`` do not show one
            sync that stopped there.
    """
    directory = task_directory(root, name)
    manifest = latest_manifest(DirectoryObjectStore(root), name)
    mark = read_mark(directory)

    if mark is not None:
        _finish_marked(root, name, manifest, mark)
        remove_mark(directory)
    elif manifest is None or manifest.epoch is None:
        _finish_unmarked(root, name, manifest)


def _finish_marked(root: Path, name: str, manifest: Manifest | None, mark: SyncMark) -> None:
    """Finish the sync ``mark`` names: adopt its segment, or make it the open log again if another writer wrote since.

    Raises:
        StoredTaskError: if neither the segment nor the open log is there.
    """
    directory = task_directory(root, name)
    named = {segment.key for segment in manifest.segments} if manifest is not None else set()
    renamed, opened = (directory / mark.segment).exists(), (directory / OPEN).exists()

    if mark.segment in named or opened:
        # The sync was committed, or it stopped before the rename: the segment, if any, is an older one.
        return

    if not renamed:
        raise StoredTaskError(f"the files of {directory} do not show where its last sync stopped")

    if mark.generation == (0 if manifest is None else manifest.generation):
        _adopt(root, name, manifest, mark.segment)
    elif mark.segment.startswith(segment_prefix(1 + (0 if manifest is None else manifest.entries))):
        # Another writer wrote a generation with the same entries, as a take over does: go on after it.
        copied_back(directory, mark.segment)


def _finish_unmarked(root: Path, name: str, manifest: Manifest | None) -> None:
    """Adopt the one segment no manifest names, as a task written in a format without epochs was synced.

    An open log that is there shows that no such sync stopped, and a task with no manifest whose
    segments are more than one was left by saves that stopped: neither is changed.
    """
    directory = task_directory(root, name)
    named = {segment.key for segment in manifest.segments} if manifest is not None else set()
    orphans = sorted(
        f"log/{path.name}" for path in (directory / "log").glob("*.jsonl") if f"log/{path.name}" not in named
    )

    if not orphans or (directory / OPEN).exists() or (manifest is None and len(orphans) > 1):
        return

    if len(orphans) > 1:
        raise StoredTaskError(f"the files of {directory} do not show where its last sync stopped")

    _adopt(root, name, manifest, orphans[0])


def _adopt(root: Path, name: str, manifest: Manifest | None, key: str) -> None:
    """Commit the segment ``key`` as the entries that follow those of ``manifest``."""
    store, directory = DirectoryObjectStore(root), task_directory(root, name)
    synced = read_log(store, name, manifest) if manifest is not None else ()
    first = len(synced) + 1

    if not key.startswith(segment_prefix(first)) or (directory / OPEN).exists():
        raise StoredTaskError(f"the files of {directory} do not show where its last sync stopped")

    entries = (*synced, *_lines(directory / key, first))
    segment = _described(directory, key, entries, first)

    commit(store, name, next_manifest(manifest, entries, segment, referenced_blobs(entries, DirectoryBlobStore(root))))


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

"""What a running task does to its files: take its next generation, sync its open log, or empty it."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ..contract import Entry
from ..ports import BlobStore
from .durable import sync_file
from .errors import StoredTaskError
from .generations import commit, next_manifest
from .layout import latest_manifest, task_directory
from .lines import referenced_blobs
from .objects import DirectoryObjectStore
from .openlog import OPEN, copied_back, renamed_to_segment
from .syncmark import remove_mark


def generation_of(root: Path, name: str) -> int:
    """Return the latest generation of the task kept under ``name`` below ``root``, or 0 if none was written."""
    manifest = latest_manifest(DirectoryObjectStore(root), name)

    return 0 if manifest is None else manifest.generation


def synced(root: Path, name: str, read: int, entries: Sequence[Entry], first: int, blobs: BlobStore) -> int:
    """Rename the open log, which holds ``entries`` from entry ``first`` on, to the next segment, and commit it.

    ``read`` is the generation the writer read last. Return the generation written.

    Raises:
        StoredTaskError: if another writer wrote a generation since ``read``. The open log is left as
            it was, also when that is found only as the generation is written, unless that writer
            wrote the same segment.
    """
    store = DirectoryObjectStore(root)
    manifest = latest_manifest(store, name)

    if (0 if manifest is None else manifest.generation) != read:
        raise StoredTaskError(f"another writer wrote a generation of {name!r} after generation {read}")

    directory = task_directory(root, name)
    segment = renamed_to_segment(directory, entries, first, read)

    try:
        generation = commit(store, name, next_manifest(manifest, entries, segment, referenced_blobs(entries, blobs)))
    except StoredTaskError:
        # Another writer wrote the generation: the segment is copied back to the open log, unless that
        # writer's manifest names it, having written the same entries in the same bytes.
        latest = latest_manifest(store, name)

        if latest is None or segment.key not in {kept.key for kept in latest.segments}:
            copied_back(directory, segment.key)

        remove_mark(directory)
        raise

    remove_mark(directory)

    return generation


def expect_discardable(directory: Path, synced_entries: int, opened: Sequence[Entry]) -> None:
    """Fail unless the task in ``directory`` holds nothing but an opening that stopped before its first step.

    Raises:
        StoredTaskError: if the task began its first step, or entries of it were synced.
    """
    if synced_entries:
        raise StoredTaskError(f"the opening of {directory.name!r} was synced: keep the task under another name")

    if any(entry.op.step > 0 for entry in opened):
        raise StoredTaskError(f"{directory.name!r} began its first step: go on with it instead")


def emptied(directory: Path) -> None:
    """Empty the open log of the task in ``directory``, and return once that is on disk."""
    with (directory / OPEN).open("r+b") as file:
        file.truncate(0)
        sync_file(file.fileno())

"""Writing a task to a store: the blobs it needs, a segment with its new entries, and a manifest of the next generation."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ..contract import Entry
from ..ports import BlobStore, ObjectStore
from .blobs import ObjectBlobStore
from .errors import StoredTaskError
from .generations import commit, next_manifest
from .handover import expect_held
from .layout import latest_manifest, task_directory
from .lines import names_log, referenced_blobs
from .manifest import Manifest
from .objects import DirectoryObjectStore
from .segments import write_segment
from .tail import held_by_one_writer


def save_task(root: Path | str, name: str, entries: Sequence[Entry], blobs: BlobStore) -> int:
    """Write the task of the log ``entries`` under ``name`` below ``root``, and return its generation.

    The task is written as `save_task_to` writes it to a `DirectoryObjectStore` of ``root``, while
    this writer holds the lock of the task's directory.

    Raises:
        StoredTaskError: if ``name`` cannot be used, if another writer holds the task, if what was
            written under it is not the start of ``entries``, or if another writer wrote the next
            generation in the meantime.
        LogInvariantError: if ``entries`` is not a valid log.
        BlobNotFound: if a blob the entries refer to is not in ``blobs``.
    """
    root = Path(root)
    lock = held_by_one_writer(task_directory(root, name))

    try:
        return save_task_to(DirectoryObjectStore(root), name, entries, blobs)
    finally:
        lock.close()


def save_task_to(
    store: ObjectStore, name: str, entries: Sequence[Entry], blobs: BlobStore, *, epoch: int | None = None
) -> int:
    """Write the task of the log ``entries`` under ``name`` in ``store``, and return its generation.

    A task that was written before under ``name`` is continued: the entries that are new go to a
    segment of their own and a manifest of the next generation, written last and only if no other
    writer wrote that generation. When nothing is new, nothing is written and the generation stays.

    A writer that gives its ``epoch`` (0 for the first writer, or what `take_over` returned) is
    stopped once a writer of a later epoch has taken the task over. Without one, the task is
    written at the epoch it is held at, and nothing stops the writer: a writer that may be taken
    over gives its epoch.

    Raises:
        TaskTakenOver: if a writer of a later epoch than ``epoch`` holds the task. Nothing is written
            then, unless the task was taken over while this writer wrote; its segment and blobs stay
            unreferenced.
        StoredTaskError: if ``name`` cannot be used, if what was written under it is not the start
            of ``entries``, if it is held at an earlier epoch than ``epoch``, or if another writer
            wrote the next generation in the meantime.
        LogInvariantError: if ``entries`` is not a valid log.
        BlobNotFound: if a blob the entries refer to is not in ``blobs``.
        ValueError: if ``epoch`` is not a whole number from 0.
    """
    previous = latest_manifest(store, name)

    if epoch is not None:
        expect_held(previous, epoch, name)

    _expect_continued(previous, entries, name)

    if previous is not None and previous.entries == len(entries):
        return previous.generation

    try:
        return _written(store, name, previous, entries, blobs)
    except StoredTaskError:
        if epoch is not None:
            expect_held(latest_manifest(store, name), epoch, name)
        raise


def _written(
    store: ObjectStore, name: str, previous: Manifest | None, entries: Sequence[Entry], blobs: BlobStore
) -> int:
    """Write the blobs ``entries`` need and the entries after ``previous``, then commit the next generation."""
    needed = referenced_blobs(entries, blobs)
    kept = ObjectBlobStore(store)

    for blob in needed:
        kept.put(blobs.get(blob))

    written = 0 if previous is None else previous.entries
    segment = write_segment(store, name, entries, written)

    return commit(store, name, next_manifest(previous, entries, segment, needed))


def _expect_continued(previous: Manifest | None, entries: Sequence[Entry], name: str) -> None:
    """Fail unless what was written under ``name`` is the start of ``entries``."""
    if previous is None:
        if not entries:
            raise StoredTaskError(f"an empty log cannot be written as {name!r}")
        return

    if len(entries) < previous.entries or not names_log(previous, entries[: previous.entries]):
        raise StoredTaskError(f"what is written as {name!r} is not the start of this log")

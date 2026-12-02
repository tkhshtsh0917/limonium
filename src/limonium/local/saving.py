"""Writing a task to disk: the blobs it needs, a segment with its new entries, and a manifest of the next generation."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ..contract import Entry
from ..ports import BlobStore
from .blobs import DirectoryBlobStore
from .errors import StoredTaskError
from .generations import commit, next_manifest
from .layout import latest_manifest, task_directory
from .lines import names_log, referenced_blobs
from .manifest import Manifest
from .segments import write_segment
from .tail import held_by_one_writer


def save_task(root: Path | str, name: str, entries: Sequence[Entry], blobs: BlobStore) -> int:
    """Write the task of the log ``entries`` under ``name`` below ``root``, and return its generation.

    A task that was written before under ``name`` is continued: the entries that are new go to a
    segment of their own and a manifest of the next generation. When nothing is new, nothing is
    written and the generation stays.

    Raises:
        StoredTaskError: if ``name`` cannot be used, if another writer holds the task, if what was
            written under it is not the start of ``entries``, or if another writer wrote the next
            generation in the meantime.
        LogInvariantError: if ``entries`` is not a valid log.
        BlobNotFound: if a blob the entries refer to is not in ``blobs``.
    """
    root = Path(root)
    directory = task_directory(root, name)
    lock = held_by_one_writer(directory)

    try:
        return _saved(root, directory, name, entries, blobs)
    finally:
        lock.close()


def _saved(root: Path, directory: Path, name: str, entries: Sequence[Entry], blobs: BlobStore) -> int:
    """Write what is new in ``entries`` as the next generation of the task in ``directory``, which this writer holds."""
    previous = latest_manifest(directory)

    _expect_continued(previous, entries, name)

    if previous is not None and previous.entries == len(entries):
        return previous.generation

    needed = referenced_blobs(entries, blobs)
    store = DirectoryBlobStore(root)

    for blob in needed:
        store.put(blobs.get(blob))

    written = 0 if previous is None else previous.entries
    segment = write_segment(directory, entries, written)

    return commit(directory, next_manifest(previous, entries, segment, needed))


def _expect_continued(previous: Manifest | None, entries: Sequence[Entry], name: str) -> None:
    """Fail unless what was written under ``name`` is the start of ``entries``."""
    if previous is None:
        if not entries:
            raise StoredTaskError(f"an empty log cannot be written as {name!r}")
        return

    if len(entries) < previous.entries or not names_log(previous, entries[: previous.entries]):
        raise StoredTaskError(f"what is written as {name!r} is not the start of this log")

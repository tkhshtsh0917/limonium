"""Writing a task to disk: the blobs it needs, a segment with its new entries, and a manifest of the next generation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from ..contract import Entry, fold, log_head, state_hash
from ..ports import BlobStore
from .blobs import DirectoryBlobStore
from .durable import create_exclusively
from .errors import StoredTaskError
from .layout import latest_manifest, manifest_path, task_directory
from .lines import names_log, referenced_blobs
from .manifest import Manifest
from .segments import write_segment


def save_task(root: Path | str, name: str, entries: Sequence[Entry], blobs: BlobStore) -> int:
    """Write the task of the log ``entries`` under ``name`` below ``root``, and return its generation.

    A task that was written before under ``name`` is continued: the entries that are new go to a
    segment of their own and a manifest of the next generation. When nothing is new, nothing is
    written and the generation stays.

    Raises:
        StoredTaskError: if ``name`` cannot be used, if what was written under it is not the start
            of ``entries``, or if another writer wrote the next generation in the meantime.
        LogInvariantError: if ``entries`` is not a valid log.
        BlobNotFound: if a blob the entries refer to is not in ``blobs``.
    """
    root = Path(root)
    directory = task_directory(root, name)
    previous = latest_manifest(directory)

    _expect_continued(previous, entries, name)

    if previous is not None and previous.entries == len(entries):
        return previous.generation

    manifest = _next_manifest(root, directory, previous, entries, blobs)

    try:
        create_exclusively(manifest_path(directory, manifest.generation), manifest.to_bytes())
    except FileExistsError as error:
        raise StoredTaskError(f"another writer wrote generation {manifest.generation} of {name!r}") from error

    return manifest.generation


def _next_manifest(
    root: Path,
    directory: Path,
    previous: Manifest | None,
    entries: Sequence[Entry],
    blobs: BlobStore,
) -> Manifest:
    """Write the blobs and the segment that are new, and return the manifest that names them with the rest."""
    state = fold(entries)
    needed = referenced_blobs(entries, blobs)
    store = DirectoryBlobStore(root)

    for blob in needed:
        store.put(blobs.get(blob))

    written, segments = (0, ()) if previous is None else (previous.entries, previous.segments)
    # A task written in the former format names no heads: they are told from the entries, which were checked.
    kept = (
        segment if segment.head else replace(segment, head=log_head(entries[: segment.last])) for segment in segments
    )

    return Manifest(
        task=entries[0].op.task,
        generation=1 if previous is None else previous.generation + 1,
        segments=(*kept, write_segment(directory, entries, written)),
        entries=len(entries),
        log_head=log_head(entries),
        state_hash=state_hash(state),
        sealed=state.sealed,
        blobs=needed,
    )


def _expect_continued(previous: Manifest | None, entries: Sequence[Entry], name: str) -> None:
    """Fail unless what was written under ``name`` is the start of ``entries``."""
    if previous is None:
        if not entries:
            raise StoredTaskError(f"an empty log cannot be written as {name!r}")
        return

    if len(entries) < previous.entries or not names_log(previous, entries[: previous.entries]):
        raise StoredTaskError(f"what is written as {name!r} is not the start of this log")

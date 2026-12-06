"""Generations of a task on disk: the manifest that adds a segment to the one before, written by one writer."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from ..contract import Entry, fold, log_head, state_hash
from .durable import create_exclusively
from .errors import StoredTaskError
from .layout import manifest_path
from .manifest import Manifest, Segment


def next_manifest(
    previous: Manifest | None, entries: Sequence[Entry], segment: Segment, blobs: tuple[str, ...]
) -> Manifest:
    """Return the manifest that adds ``segment``, the last entries of ``entries``, to ``previous``."""
    state = fold(entries)
    segments = () if previous is None else previous.segments
    # A task written in the former format names no heads: they are told from the entries, which were checked.
    kept = (
        segment if segment.head else replace(segment, head=log_head(entries[: segment.last])) for segment in segments
    )

    return Manifest(
        task=entries[0].op.task,
        generation=1 if previous is None else previous.generation + 1,
        segments=(*kept, segment),
        entries=len(entries),
        log_head=log_head(entries),
        state_hash=state_hash(state),
        sealed=state.sealed,
        blobs=blobs,
        # A task written in an earlier format was held by one writer: it goes on at epoch 0.
        epoch=0 if previous is None or previous.epoch is None else previous.epoch,
    )


def commit(directory: Path, manifest: Manifest) -> int:
    """Write ``manifest`` as the generation it names, and return the generation.

    Raises:
        StoredTaskError: if another writer wrote that generation in the meantime.
    """
    try:
        create_exclusively(manifest_path(directory, manifest.generation), manifest.to_bytes())
    except FileExistsError as error:
        raise StoredTaskError(f"another writer wrote generation {manifest.generation} of {directory.name!r}") from error

    return manifest.generation

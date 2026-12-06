"""Generations of a task in a store: the manifest that adds a segment to the one before, written once."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from ..contract import Entry, fold, log_head, state_hash
from ..ports import ObjectStore
from .errors import StoredTaskError
from .layout import manifest_key
from .manifest import Manifest, Segment


def next_manifest(
    previous: Manifest | None, entries: Sequence[Entry], segment: Segment, blobs: tuple[str, ...]
) -> Manifest:
    """Return the manifest that adds ``segment``, the last entries of ``entries``, to ``previous``."""
    state = fold(entries)
    kept = () if previous is None else with_heads(previous.segments, entries)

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


def handed_over(previous: Manifest, entries: Sequence[Entry]) -> Manifest:
    """Return the next generation after ``previous``, the same task held by a writer of the next epoch.

    ``entries`` are the log ``previous`` names, read back and checked.
    """
    return replace(
        previous,
        generation=previous.generation + 1,
        segments=with_heads(previous.segments, entries),
        log_head=log_head(entries),
        log_sha256=None,
        epoch=(previous.epoch or 0) + 1,
    )


def with_heads(segments: tuple[Segment, ...], entries: Sequence[Entry]) -> tuple[Segment, ...]:
    """Return ``segments``, each naming the head of the log after it.

    A task written in the former format names no heads: they are told from ``entries``, which were checked.
    """
    return tuple(
        segment if segment.head else replace(segment, head=log_head(entries[: segment.last])) for segment in segments
    )


def commit(store: ObjectStore, name: str, manifest: Manifest) -> int:
    """Write ``manifest`` as the generation it names of the task kept under ``name``, and return the generation.

    Raises:
        StoredTaskError: if another writer wrote that generation in the meantime.
    """
    if not store.put_new(manifest_key(name, manifest.generation), manifest.to_bytes()):
        raise StoredTaskError(f"another writer wrote generation {manifest.generation} of {name!r}")

    return manifest.generation

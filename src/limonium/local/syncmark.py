"""The mark a running task leaves while it syncs: which segment its open log becomes, after which generation.

A sync writes the mark before it renames the open log and removes it once the next generation is
written. Opening the task again finishes the sync the mark names, and no other: a segment that
`save_task_to` left without a manifest, perhaps by a writer that was taken over, is never taken
for the open log of a sync that stopped.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..contract import CanonicalValue, canonical_bytes
from ..ports import object_key
from .durable import sync_directory, write_atomically
from .errors import StoredTaskError

# The file of a running task that holds the mark, beside its open log.
MARK = "sync.json"
MARK_FORMAT = "limonium-sync@1"


@dataclass(frozen=True, slots=True)
class SyncMark:
    """A sync under way: the open log becomes the segment ``segment``, after generation ``generation``."""

    generation: int
    segment: str


def write_mark(directory: Path, mark: SyncMark) -> None:
    """Leave ``mark`` in the task's ``directory``, and return once it is on disk."""
    document: dict[str, CanonicalValue] = {
        "format": MARK_FORMAT,
        "generation": mark.generation,
        "segment": mark.segment,
    }

    write_atomically(directory / MARK, canonical_bytes(document))


def read_mark(directory: Path) -> SyncMark | None:
    """Return the mark left in the task's ``directory``, or None if there is none.

    Raises:
        StoredTaskError: if the mark does not read as one.
    """
    try:
        document = json.loads((directory / MARK).read_bytes())
    except FileNotFoundError:
        return None
    except ValueError as error:
        raise StoredTaskError(f"{directory / MARK} is not a mark of a sync: {error}") from error

    if not _is_mark(document):
        raise StoredTaskError(f"{directory / MARK} is not a mark of a sync in the format {MARK_FORMAT}")

    return SyncMark(document["generation"], document["segment"])


def remove_mark(directory: Path) -> None:
    """Remove the mark from the task's ``directory``, if one is there, and return once that is on disk."""
    (directory / MARK).unlink(missing_ok=True)
    sync_directory(directory)


def _is_mark(document: object) -> bool:
    if not isinstance(document, dict) or set(document) != {"format", "generation", "segment"}:
        return False

    generation, segment = document["generation"], document["segment"]
    counted = isinstance(generation, int) and not isinstance(generation, bool) and generation >= 0

    return document["format"] == MARK_FORMAT and counted and isinstance(segment, str) and _is_segment(segment)


def _is_segment(key: str) -> bool:
    try:
        object_key(key)
    except ValueError:
        return False

    return key.startswith("log/") and key.endswith(".jsonl")

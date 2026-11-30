"""A writer of notes that writes again what the log records it wrote, in the order it wrote it."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from typing import cast

from ..calls import STATE_NOTES, purpose_of
from ..contract import Entry
from ..ports import Advice, BlobStore, TaskView
from .completions import recorded_completion
from .tools import ReplayError


class RecordedWriter:
    """Gives the notes the log records, one after another."""

    def __init__(self, name: str, notes: deque[Advice]) -> None:
        self.name = name
        self._notes = notes

    def write(self, view: TaskView) -> Advice:
        """Return the next notes the log records, whatever the task looks like."""
        if not self._notes:
            raise ReplayError(f"the log holds no further notes from {self.name}")

        return self._notes.popleft()


def recorded_writer(entries: Sequence[Entry], blobs: BlobStore, name: str | None) -> RecordedWriter | None:
    """Return a writer by the name ``name`` that writes what the log records, or None if the task had no writer."""
    if name is None:
        return None

    notes: deque[Advice] = deque()

    for entry in entries:
        if purpose_of(entry) == STATE_NOTES:
            body = entry.op.body
            prompt = blobs.get(cast(str, body["input_blob"])).decode("utf-8")
            notes.append(Advice(prompt, recorded_completion(body, blobs)))

    return RecordedWriter(name, notes)

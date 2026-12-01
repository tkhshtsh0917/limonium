"""The runs of a recorded task: the stretches of its log between the points where it went on after its process stopped."""

from __future__ import annotations

from collections.abc import Sequence

from ..contract import Entry
from ..episode import Episode
from ..ports import BlobStore
from .schedule import carry_out, driven, resumptions


class Runs:
    """The runs of the log ``entries``: one more than the times the task went on after its process stopped."""

    def __init__(self, entries: Sequence[Entry]) -> None:
        self._entries = entries
        self._starts = [0, *resumptions(entries)]

    def __len__(self) -> int:
        return len(self._starts)

    def part(self, number: int) -> Sequence[Entry]:
        """Return the entries of run ``number``: from the entry that began it up to the one that began the next."""
        first, after = self._starts[number], self._next(number)

        return [entry for entry in self._entries if first <= entry.seq and (after is None or entry.seq < after)]

    def limit(self, number: int) -> int | None:
        """Return the last position run ``number`` reached before its process stopped, or None for the last run."""
        after = self._next(number)

        return None if after is None else after - 1

    def driven(self, number: int) -> list[Entry]:
        """Return what whoever drove run ``number`` did after it began, in order."""
        return [entry for entry in driven(self.part(number)) if entry.seq != self._starts[number]]

    @staticmethod
    def carry_out(episode: Episode, entry: Entry, blobs: BlobStore) -> None:
        """Do again in ``episode`` what caused ``entry``."""
        carry_out(episode, entry, blobs)

    def _next(self, number: int) -> int | None:
        return self._starts[number + 1] if number + 1 < len(self._starts) else None

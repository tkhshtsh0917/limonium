"""A log that refuses to grow past a position, as the log of a task whose process stopped there did."""

from __future__ import annotations

from collections.abc import Sequence

from ..contract import Entry
from ..memory import MemoryLog


class Halted(Exception):
    """A replay reached the position where the recorded process stopped."""


class CappedLog:
    """A log in memory that refuses entries past `limit`, when there is one."""

    def __init__(self) -> None:
        self._log = MemoryLog()
        self.limit: int | None = None

    def append(self, entry: Entry) -> None:
        """Add ``entry`` at the end.

        Raises:
            Halted: if ``entry`` would go past the limit. Nothing is added then.
        """
        if self.limit is not None and entry.seq > self.limit:
            raise Halted(entry.seq)

        self._log.append(entry)

    def entries(self) -> Sequence[Entry]:
        """Return every entry so far, in order."""
        return self._log.entries()

    def fork(self) -> MemoryLog:
        """Return a log with the same entries that grows on its own, without a limit."""
        return self._log.fork()

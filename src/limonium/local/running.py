"""The log of a running task in one file: every entry is on disk before `append` returns."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from types import TracebackType

from ..contract import Entry, entry_line
from ..memory import MemoryLog
from ..ports import Log
from .durable import create_exclusively, sync_file
from .lines import segment_bytes
from .tail import open_locked, recovered


class FileLog:
    """The log of one task in the file ``path``, which one writer keeps at a time.

    Every entry is written as its line and synced before `append` returns, so the file holds the
    lines of a segment of the task. Opening the file reads its entries back. A last line cut off
    before its end is removed, since it was never acknowledged; anything else that does not read as
    the log stops the opening. A branch goes to the file ``branch_to`` names, or stays in memory.

    The file may hold a log from entry ``first`` on, when the entries before it are kept elsewhere.

    Raises:
        StoredTaskError: if another writer keeps the file, or it does not hold the entries of a log.
    """

    def __init__(self, path: Path | str, branch_to: Callable[[], Path] | None = None, *, first: int = 1) -> None:
        self._path = Path(path)
        self._branch_to = branch_to
        self._first = first
        self._file = open_locked(self._path)

        try:
            self._entries = recovered(self._file, self._path, first)
        except BaseException:
            self._file.close()
            raise

        self._size = self._file.seek(0, 2)

    @property
    def path(self) -> Path:
        """The file that holds the log."""
        return self._path

    def append(self, entry: Entry) -> None:
        """Add ``entry`` at the end, and return once its line is on disk.

        Raises:
            ValueError: if ``entry`` does not take the next position of the log.
            OSError: if the line cannot be written. The file is left as it was before.
        """
        if entry.seq != self._first + len(self._entries):
            raise ValueError(f"entry {entry.seq} does not follow entry {self._first + len(self._entries) - 1}")

        line = entry_line(entry) + b"\n"

        try:
            self._file.write(line)
            self._file.flush()
            sync_file(self._file.fileno())
        except OSError:
            self._file.truncate(self._size)
            raise

        self._size += len(line)
        self._entries.append(entry)

    def entries(self) -> Sequence[Entry]:
        """Return every entry the file holds, in order."""
        return tuple(self._entries)

    def fork(self) -> Log:
        """Return a log with the entries so far: in the new file that ``branch_to`` names, or in memory.

        Raises:
            FileExistsError: if the file that ``branch_to`` names exists already.
            ValueError: if the file does not hold the log from its start.
        """
        if self._first != 1:
            raise ValueError(f"{self._path} holds the log from entry {self._first} on: fork the task that holds it")

        if self._branch_to is None:
            return MemoryLog(self._entries)

        path = self._branch_to()
        create_exclusively(path, segment_bytes(self._entries))

        return FileLog(path, self._branch_to)

    def close(self) -> None:
        """Let go of the file, so that another writer may keep it."""
        self._file.close()

    def __enter__(self) -> FileLog:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self.close()

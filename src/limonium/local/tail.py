"""Opening the file of a running log for its one writer, and reading back what it holds."""

from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

from ..contract import Entry, OpValidationError, parse_entry_line
from .durable import sync_directory, sync_file
from .errors import StoredTaskError

# The file a writer of a task holds a lock on, whether it runs the task or saves it.
WRITER_LOCK = "writer.lock"


def held_by_one_writer(directory: Path) -> BinaryIO:
    """Hold the lock of the task in ``directory`` for this writer, creating the directory if need be.

    Raises:
        StoredTaskError: if another writer holds the task.
    """
    return open_locked(directory / WRITER_LOCK)


def open_locked(path: Path) -> BinaryIO:
    """Open ``path`` to read and to add at its end, creating it if need be, and keep it from any other writer.

    Raises:
        StoredTaskError: if another writer keeps the file.
    """
    import fcntl  # Only on POSIX systems, as the files of tasks are.

    path.parent.mkdir(parents=True, exist_ok=True)
    created = not path.exists()
    file = path.open("a+b")

    try:
        fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        file.close()
        raise StoredTaskError(f"another writer keeps {path}") from None

    if created:
        sync_file(file.fileno())
        sync_directory(path.parent)

    return file


def recovered(file: BinaryIO, path: Path, first: int = 1) -> list[Entry]:
    """Return the entries the open ``file`` holds, after removing a last line that was cut off before its end.

    Raises:
        StoredTaskError: if a whole line is not an entry, or the entries are not those of a log from entry ``first``.
    """
    file.seek(0)
    data = file.read()
    end = data.rfind(b"\n") + 1

    if end < len(data):
        file.truncate(end)
        sync_file(file.fileno())

    try:
        entries = [parse_entry_line(line) for line in data[:end].split(b"\n")[:-1]]
    except OpValidationError as error:
        raise StoredTaskError(f"{path} holds a whole line that is not an entry: {error}") from error

    if [entry.seq for entry in entries] != list(range(first, first + len(entries))):
        raise StoredTaskError(f"{path} does not hold the entries of a log from entry {first}, in order")

    return entries

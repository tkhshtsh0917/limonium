"""Writing files so that a reader finds either the whole file or none of it."""

from __future__ import annotations

import os
import secrets
from pathlib import Path


def write_atomically(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path``, replacing what is there, once it has reached the disk."""
    temporary = _written_aside(path, data)

    os.replace(temporary, path)
    sync_directory(path.parent)


def create_exclusively(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path``, which must not exist yet.

    Raises:
        FileExistsError: if ``path`` exists, also when another writer created it in the meantime.
    """
    temporary = _written_aside(path, data)

    try:
        # A link to a name that exists fails, and the file appears whole or not at all.
        os.link(temporary, path)
    finally:
        temporary.unlink()

    sync_directory(path.parent)


def _written_aside(path: Path, data: bytes) -> Path:
    """Write ``data`` to a new file next to ``path`` and return the new file once it is on disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")

    with temporary.open("xb") as file:
        file.write(data)
        file.flush()
        sync_file(file.fileno())

    return temporary


def sync_file(handle: int) -> None:
    """Make what was written to the open file ``handle`` durable, past the drive's cache where the platform can."""
    import fcntl  # Only on POSIX systems, as the files of tasks are.

    full = getattr(fcntl, "F_FULLFSYNC", None)

    if full is None:
        os.fsync(handle)
        return

    try:
        fcntl.fcntl(handle, full)
    except OSError:
        # A file system that takes no full sync gets the ordinary one, which is the most it offers.
        os.fsync(handle)


def sync_directory(directory: Path) -> None:
    """Make the names in ``directory`` durable, where the platform lets a directory be synced."""
    try:
        handle = os.open(directory, os.O_RDONLY)
    except OSError:
        return

    try:
        os.fsync(handle)
    except OSError:
        pass
    finally:
        os.close(handle)

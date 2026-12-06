"""The epoch a running task was opened at, kept in the lock of its task, and the check made on opening it again.

A running task adds the epoch of the latest generation to ``writer.lock`` when it opens, a line for
each epoch it held. If the
task is taken over in the meantime, the entries of its open log were recorded at an earlier epoch
than the latest, and opening the task again stops instead of going on with them after the
generation of the writer that took it over.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import BinaryIO

from ..contract import CanonicalValue, Entry, canonical_bytes
from .durable import sync_file
from .errors import TaskTakenOver
from .openlog import OPEN
from .running import FileLog


def held_epoch(lock: BinaryIO) -> int | None:
    """Return the last epoch written whole into the open ``lock``, or None if it holds none, as before 0.3.1."""
    lock.seek(0)

    for line in reversed(lock.read().splitlines()):
        epoch = _epoch_in(line)

        if epoch is not None:
            return epoch

    return None


def hold_epoch(lock: BinaryIO, epoch: int) -> None:
    """Add ``epoch`` to the open ``lock`` if it is not the last one held, and return once it is on disk.

    The lock only grows, a line for each epoch: a write cut off leaves the epoch before it readable,
    and the check stays as strict as it was.
    """
    if held_epoch(lock) != epoch:
        document: dict[str, CanonicalValue] = {"epoch": epoch}
        lock.write(b"\n" + canonical_bytes(document) + b"\n")
        lock.flush()

    # Synced also when nothing was added: a writer that stopped before its sync may have left the line.
    sync_file(lock.fileno())


def own_open_log(directory: Path, first: int, before: int | None, latest: int, name: str) -> FileLog:
    """Open the open log of the task in ``directory`` from entry ``first``, unless it holds another epoch's entries.

    ``before`` is the epoch the task was last opened at, and ``latest`` the epoch of its latest generation.

    Raises:
        TaskTakenOver: if the open log holds entries recorded at an earlier epoch than ``latest``.
    """
    log = FileLog(directory / OPEN, first=first)

    try:
        _expect_own(before, latest, log.entries(), name)
    except BaseException:
        log.close()
        raise

    return log


def _expect_own(before: int | None, latest: int, opened: Sequence[Entry], name: str) -> None:
    """Fail if the open log holds entries recorded at the epoch ``before``, earlier than the ``latest``.

    Raises:
        TaskTakenOver: if so. The entries stay in the open log; moving it aside drops them.
    """
    if opened and before is not None and before < latest:
        raise TaskTakenOver(
            f"{name!r} was taken over at epoch {latest}; its open log holds entries recorded at epoch {before}: "
            "move open.jsonl aside to drop them and go on from the latest generation"
        )


def _epoch_in(line: bytes) -> int | None:
    try:
        document = json.loads(line)
    except ValueError:
        return None

    epoch = document.get("epoch") if isinstance(document, dict) else None

    return epoch if type(epoch) is int and epoch >= 0 else None

"""The head of a log: one digest that stands for every entry of the log up to a position, in their order.

The head of the empty log is `LOG_ORIGIN`. Every entry moves it on: the next head is the SHA-256
digest of the head before, as its 32 bytes, followed by the byte form of the entry. Two logs with
the same head at a position hold the same entries up to it, and a head is carried on from any
position with the entries after it alone. Heads are derived: no entry records one.
"""

from __future__ import annotations

from collections.abc import Iterable

from .hashing import is_digest, sha256_hex
from .ops import Entry, entry_line

# The head of a log that holds no entry yet.
LOG_ORIGIN = sha256_hex(b"limonium-log@0\n")


def extend_head(head: str, entry: Entry) -> str:
    """Return the head of a log whose head was ``head`` before ``entry`` was added.

    Raises:
        ValueError: if ``head`` is not a digest.
    """
    _expect_head(head)

    return sha256_hex(bytes.fromhex(head) + entry_line(entry))


def log_head(entries: Iterable[Entry], start: str = LOG_ORIGIN) -> str:
    """Return the head of the log ``entries``, or of a log whose head was ``start`` before them.

    Raises:
        ValueError: if ``start`` is not a digest.
    """
    _expect_head(start)
    head = start

    for entry in entries:
        head = extend_head(head, entry)

    return head


def _expect_head(head: str) -> None:
    if not is_digest(head):
        raise ValueError(f"{head!r} is not the head of a log")

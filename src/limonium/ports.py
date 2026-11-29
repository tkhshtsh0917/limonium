"""Ports: what the kernel needs from the outside, stated without saying how it is provided."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .contract import Entry


class BlobNotFound(KeyError):
    """A blob was asked for that the store does not hold."""


class Clock(Protocol):
    """A source of the current time. Time is recorded, and never used to compute state."""

    def now_ms(self) -> int:
        """Return the current time as Unix milliseconds (UTC)."""
        ...


class BlobStore(Protocol):
    """Immutable byte strings, each identified by the SHA-256 digest of its content."""

    def put(self, data: bytes) -> str:
        """Store ``data`` and return its identifier. Storing the same content again changes nothing."""
        ...

    def get(self, blob: str) -> bytes:
        """Return the content of ``blob``.

        Raises:
            BlobNotFound: if the store does not hold it.
        """
        ...

    def __contains__(self, blob: str) -> bool: ...


class Log(Protocol):
    """The append-only log of one task. The kernel checks what is appended; a log only keeps it."""

    def append(self, entry: Entry) -> None:
        """Add ``entry`` at the end."""
        ...

    def entries(self) -> Sequence[Entry]:
        """Return every entry so far, in order."""
        ...

    def fork(self) -> Log:
        """Return a log that starts with the entries so far and grows independently of this one."""
        ...


class Extractor(Protocol):
    """Turns what was fetched into text. The same version gives the same text for the same bytes."""

    @property
    def name(self) -> str:
        """The extractor's name and version, as in ``plain@1``."""
        ...

    def extract(self, raw: bytes) -> bytes:
        """Return the text of ``raw`` in UTF-8."""
        ...

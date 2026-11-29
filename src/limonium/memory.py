"""Stores that live in memory: enough for experiments, gone with the process."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from .contract import Entry, blob_id
from .ports import BlobNotFound


class MemoryBlobStore:
    """Blobs in a dictionary."""

    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}

    def put(self, data: bytes) -> str:
        """Store ``data`` and return its identifier."""
        blob = blob_id(data)

        self._blobs.setdefault(blob, data)

        return blob

    def get(self, blob: str) -> bytes:
        """Return the content of ``blob``.

        Raises:
            BlobNotFound: if nothing was stored under that identifier.
        """
        try:
            return self._blobs[blob]
        except KeyError:
            raise BlobNotFound(blob) from None

    def __contains__(self, blob: str) -> bool:
        return blob in self._blobs


class MemoryLog:
    """A log in a list. A fork copies the list; the entries themselves are immutable and shared."""

    def __init__(self, entries: Iterable[Entry] = ()) -> None:
        self._entries = list(entries)

    def append(self, entry: Entry) -> None:
        """Add ``entry`` at the end."""
        self._entries.append(entry)

    def entries(self) -> Sequence[Entry]:
        """Return every entry so far, in order."""
        return tuple(self._entries)

    def fork(self) -> MemoryLog:
        """Return a log with the same entries that grows on its own."""
        return MemoryLog(self._entries)

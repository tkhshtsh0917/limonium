"""Stores that live in memory: a log, blobs and objects, enough for experiments and tests, gone with the process."""

from __future__ import annotations

import threading
from collections.abc import Iterable, Sequence

from .contract import Entry, blob_id
from .ports import BlobNotFound, ObjectNotFound, object_key, object_range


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


class MemoryObjectStore:
    """Objects in a dictionary, under keys that follow the rule of keys."""

    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}
        self._lock = threading.Lock()

    def put(self, key: str, data: bytes) -> None:
        """Write ``data`` under ``key``, in place of what is there."""
        with self._lock:
            self._objects[object_key(key)] = bytes(data)

    def put_new(self, key: str, data: bytes) -> bool:
        """Write ``data`` under ``key`` if nothing is there, and say whether it was written."""
        full = object_key(key)

        # Looking and writing under one lock: of the writers that race for the key, exactly one wins.
        with self._lock:
            if full in self._objects:
                return False

            self._objects[full] = bytes(data)
            return True

    def get(self, key: str, start: int = 0, end: int | None = None) -> bytes:
        """Return the bytes ``start`` to ``end`` of ``key``.

        Raises:
            ObjectNotFound: if nothing is kept under ``key``.
            ValueError: if the range is not within ``0 <= start <= end``.
        """
        try:
            data = self._objects[object_key(key)]
        except KeyError:
            raise ObjectNotFound(key) from None

        first, last = object_range(len(data), start, end)
        return data[first:last]

    def keys(self, prefix: str = "") -> list[str]:
        """Return, in increasing order, every key that begins with ``prefix``."""
        return sorted(key for key in self._objects if key.startswith(prefix))

"""What keeping tasks in a store of objects cost: the requests it was sent, and the bytes that went each way.

Unlike the bill of a task, these are counted as the requests are made, not read from a log: a log
does not record how its task was kept. An object storage charges by requests of each kind and by
the bytes it sends out, so those are what is counted.
"""

from __future__ import annotations

import threading
from collections import Counter
from dataclasses import dataclass, field

from ..ports import ObjectStore


@dataclass
class StoreCounts:
    """The requests a store was sent, by kind, and the bytes sent to it and received from it.

    Several threads may add to one count.
    """

    requests: Counter[str] = field(default_factory=Counter)
    sent: int = 0
    received: int = 0

    def __post_init__(self) -> None:
        # Not a field, so that the counts can be compared and copied. dataclasses.asdict copies a Counter
        # wrongly: as_dict reads the counts as plain values.
        self._lock = threading.Lock()

    def __getstate__(self) -> dict[str, object]:
        return {"requests": self.requests, "sent": self.sent, "received": self.received}

    def __setstate__(self, state: dict[str, object]) -> None:
        self.__dict__.update(state)
        self._lock = threading.Lock()

    def as_dict(self) -> dict[str, object]:
        """Return the counts as plain values: the requests by kind, and the bytes sent and received."""
        with self._lock:
            return {"requests": dict(self.requests), "sent": self.sent, "received": self.received}

    def add(self, request: str, sent: int = 0, received: int = 0) -> None:
        """Count one request of the kind ``request``, which sent ``sent`` bytes and received ``received``."""
        with self._lock:
            self.requests[request] += 1
            self.sent += sent
            self.received += received


class CountedObjectStore:
    """``store``, with every call to it counted in ``counts`` under the name of the call.

    It counts what was asked of the store, whatever the store does to answer, and counts a call that
    failed (a key that is not there is asked for whenever a blob is written). A store in a bucket may
    send more than one request for one call (`limonium.s3.S3ObjectStore` counts those itself).
    """

    def __init__(self, store: ObjectStore, counts: StoreCounts | None = None) -> None:
        self._store = store
        self.counts = StoreCounts() if counts is None else counts

    def put(self, key: str, data: bytes) -> None:
        """Write ``data`` under ``key`` in the store, in place of what is there."""
        try:
            self._store.put(key, data)
        finally:
            self.counts.add("put", sent=len(data))

    def put_new(self, key: str, data: bytes) -> bool:
        """Write ``data`` under ``key`` in the store if nothing is there, and say whether it was written."""
        try:
            return self._store.put_new(key, data)
        finally:
            self.counts.add("put_new", sent=len(data))

    def get(self, key: str, start: int = 0, end: int | None = None) -> bytes:
        """Return the bytes ``start`` to ``end`` of ``key`` from the store. A call that fails is counted too."""
        data = b""

        try:
            data = self._store.get(key, start, end)
            return data
        finally:
            self.counts.add("get", received=len(data))

    def keys(self, prefix: str = "") -> list[str]:
        """Return, in increasing order, every key of the store that begins with ``prefix``."""
        try:
            return self._store.keys(prefix)
        finally:
            self.counts.add("keys")

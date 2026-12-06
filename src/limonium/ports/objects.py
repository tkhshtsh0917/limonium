"""Objects: byte strings under keys, as an object storage keeps them, and the rule a key must follow.

A key names an object the way a path names a file, and reads the same in every store: the local
directory, a store in memory and an S3-compatible bucket all keep a task under the same keys. Writing
a key that is new is the one step a store makes atomic for its callers (`put_new`); everything else
is either written once under a key named by its content, or read.
"""

from __future__ import annotations

import re
from typing import Protocol

MAX_KEY = 1024
_PART = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")


class ObjectNotFound(KeyError):
    """An object was asked for that the store does not hold."""


def object_key(key: str) -> str:
    """Return ``key`` once it follows the rule of keys.

    A key is one or more parts joined by ``/``. A part holds letters, digits, dots, underscores and
    hyphens, and does not begin with a dot: a local store writes each object aside under a name that
    begins with one before it moves it into place. A key is at most `MAX_KEY` characters.

    Raises:
        ValueError: if ``key`` does not follow the rule.
    """
    if not 0 < len(key) <= MAX_KEY or not all(_PART.fullmatch(part) for part in key.split("/")):
        raise ValueError(f"{key!r} is not a key of an object")

    return key


def object_range(size: int, start: int, end: int | None) -> tuple[int, int]:
    """Return the bytes ``start`` to ``end`` of an object of ``size`` bytes as a range within it.

    An end past the object, or None, stops at its end, as an HTTP range does.

    Raises:
        ValueError: if the range is not within ``0 <= start <= end``.
    """
    stop = size if end is None else min(end, size)

    if start < 0 or (end is not None and end < start):
        raise ValueError(f"bytes {start} to {end} are not a range")

    return min(start, stop), stop


class ObjectStore(Protocol):
    """Objects under keys. An object is written whole: a reader finds all of it or none of it."""

    def put(self, key: str, data: bytes) -> None:
        """Write ``data`` under ``key``, in place of what is there.

        Only for objects whose key names their content, which every write would write the same.
        """
        ...

    def put_new(self, key: str, data: bytes) -> bool:
        """Write ``data`` under ``key`` if nothing is there, and say whether it was written.

        Of writers that try the same new key at once, exactly one succeeds; what it wrote stays.
        """
        ...

    def get(self, key: str, start: int = 0, end: int | None = None) -> bytes:
        """Return the bytes ``start`` to ``end`` (not included; the end of the object if None) of ``key``.

        Raises:
            ObjectNotFound: if the store holds nothing under ``key``.
            ValueError: if the range is not within ``0 <= start <= end``.
        """
        ...

    def keys(self, prefix: str = "") -> list[str]:
        """Return, in increasing order, every key the store holds that begins with ``prefix``."""
        ...

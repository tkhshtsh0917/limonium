"""The entries of a log as the bytes of its segments, and the blobs its entries refer to."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator, Mapping, Sequence

from ..contract import CanonicalValue, Entry, entry_line, is_digest
from ..ports import BlobStore


def segment_bytes(entries: Sequence[Entry]) -> bytes:
    """Return ``entries`` as a segment: the byte form of each entry, each ending a line."""
    return b"".join(entry_line(entry) + b"\n" for entry in entries)


def log_digest(entries: Sequence[Entry]) -> str:
    """Return the digest of the segments that hold ``entries``, joined in order."""
    return hashlib.sha256(segment_bytes(entries)).hexdigest()


def referenced_blobs(entries: Sequence[Entry], blobs: BlobStore) -> tuple[str, ...]:
    """Return, in order, the blobs that ``entries`` refer to.

    A blob is referred to when its identifier stands as a string anywhere in the body of an entry,
    whatever the field. Digests that are not blobs, such as the identifiers of claims, are not in
    the store and are left out.
    """
    named = {text for entry in entries for text in _strings(entry.op.body) if is_digest(text)}

    return tuple(sorted(blob for blob in named if blob in blobs))


def _strings(value: CanonicalValue) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for member in value.values():
            yield from _strings(member)
    elif isinstance(value, Sequence):
        for item in value:
            yield from _strings(item)

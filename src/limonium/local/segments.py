"""The segments of a log in a store: writing the entries that are new, and reading a log back segment by segment."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from ..contract import LOG_ORIGIN, Entry, OpValidationError, log_head, parse_entry_line
from ..ports import ObjectNotFound, ObjectStore
from .errors import StoredTaskError
from .layout import segment_key, task_prefix
from .lines import segment_bytes
from .manifest import Manifest, Segment


def write_segment(store: ObjectStore, name: str, entries: Sequence[Entry], written: int) -> Segment:
    """Write the entries after the first ``written`` as a segment, and return it with the head of the whole log."""
    new = entries[written:]
    data = segment_bytes(new)
    digest = hashlib.sha256(data).hexdigest()
    key = segment_key(new[0].seq, new[-1].seq, digest)

    store.put(task_prefix(name) + key, data)

    return Segment(new[0].seq, new[-1].seq, key, len(data), digest, log_head(entries))


def read_log(store: ObjectStore, name: str, manifest: Manifest) -> tuple[Entry, ...]:
    """Read the segments in order. Where a segment names the head of the log after it, the log must arrive there."""
    entries: list[Entry] = []
    head = LOG_ORIGIN
    prefix = task_prefix(name)

    for segment in manifest.segments:
        read = _read_segment(store, prefix + segment.key, segment)
        head = log_head(read, head)
        _expect(segment.head in (None, head), f"{prefix}{segment.key} does not continue the log before it")
        entries.extend(read)

    return tuple(entries)


def _read_segment(store: ObjectStore, key: str, segment: Segment) -> list[Entry]:
    try:
        data = store.get(key)
    except ObjectNotFound:
        raise StoredTaskError(f"the segment {key} is missing") from None
    except ValueError:
        raise StoredTaskError(f"a manifest names the segment {key!r}, which is not a key") from None

    _expect(len(data) == segment.size and hashlib.sha256(data).hexdigest() == segment.sha256, f"{key} is damaged")
    _expect(data.endswith(b"\n"), f"{key} does not end a line")

    try:
        entries = [parse_entry_line(line) for line in data[:-1].split(b"\n")]
    except OpValidationError as error:
        raise StoredTaskError(f"{key} holds a line that is not an entry: {error}") from error

    expected = list(range(segment.first, segment.last + 1))
    _expect(
        [entry.seq for entry in entries] == expected, f"{key} does not hold entries {segment.first} to {segment.last}"
    )

    return entries


def _expect(holds: bool, message: str) -> None:
    if not holds:
        raise StoredTaskError(message)

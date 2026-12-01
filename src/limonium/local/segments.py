"""The segments of a log on disk: writing the entries that are new, and reading a log back segment by segment."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

from ..contract import LOG_ORIGIN, Entry, OpValidationError, log_head, parse_entry_line
from .durable import write_atomically
from .errors import StoredTaskError
from .layout import segment_key
from .lines import segment_bytes
from .manifest import Manifest, Segment


def write_segment(directory: Path, entries: Sequence[Entry], written: int) -> Segment:
    """Write the entries after the first ``written`` as a segment, and return it with the head of the whole log."""
    new = entries[written:]
    data = segment_bytes(new)
    key = segment_key(new[0].seq, new[-1].seq)

    write_atomically(directory / key, data)

    return Segment(new[0].seq, new[-1].seq, key, len(data), hashlib.sha256(data).hexdigest(), log_head(entries))


def read_log(directory: Path, manifest: Manifest) -> tuple[Entry, ...]:
    """Read the segments in order. Where a segment names the head of the log after it, the log must arrive there."""
    entries: list[Entry] = []
    head = LOG_ORIGIN

    for segment in manifest.segments:
        read = _read_segment(directory, segment)
        head = log_head(read, head)
        _expect(segment.head in (None, head), f"{directory / segment.key} does not continue the log before it")
        entries.extend(read)

    return tuple(entries)


def _read_segment(directory: Path, segment: Segment) -> list[Entry]:
    path = directory / segment.key

    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise StoredTaskError(f"the segment {path} is missing") from None

    _expect(len(data) == segment.size and hashlib.sha256(data).hexdigest() == segment.sha256, f"{path} is damaged")
    _expect(data.endswith(b"\n"), f"{path} does not end a line")

    try:
        entries = [parse_entry_line(line) for line in data[:-1].split(b"\n")]
    except OpValidationError as error:
        raise StoredTaskError(f"{path} holds a line that is not an entry: {error}") from error

    expected = list(range(segment.first, segment.last + 1))
    _expect(
        [entry.seq for entry in entries] == expected, f"{path} does not hold entries {segment.first} to {segment.last}"
    )

    return entries


def _expect(holds: bool, message: str) -> None:
    if not holds:
        raise StoredTaskError(message)

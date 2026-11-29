"""Entries as lines of a log file: one envelope in canonical JSON on each line."""

from __future__ import annotations

import json

from ..canonical import canonical_bytes
from .envelope import decode_entry, encode_entry
from .errors import OpValidationError
from .model import Entry


def entry_line(entry: Entry) -> bytes:
    """Return the one byte form of ``entry``: canonical JSON without a line terminator."""
    return canonical_bytes(encode_entry(entry))


def parse_entry_line(line: bytes) -> Entry:
    """Read an entry from its byte form.

    Raises:
        OpValidationError: if the line is not UTF-8, not JSON, contains a float or a duplicate
            member, is not a valid entry, or is not in canonical form.
    """
    try:
        envelope = json.loads(
            line.decode("utf-8"),
            object_pairs_hook=_object_without_duplicates,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise OpValidationError(f"a log line is not valid JSON in UTF-8: {error}") from error

    if not isinstance(envelope, dict):
        raise OpValidationError("a log line must hold one JSON object")

    entry = decode_entry(envelope)

    if entry_line(entry) != line:
        raise OpValidationError(f"the line of entry {entry.seq} is not in canonical form")

    return entry


def _object_without_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    members = dict(pairs)

    if len(members) != len(pairs):
        raise OpValidationError("a JSON object in a log line repeats a member")

    return members


def _reject_number(text: str) -> object:
    raise OpValidationError(f"a log line may hold integers only, got {text}")

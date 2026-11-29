"""The one byte form of a log entry: writing an entry as a line, and reading a line strictly."""

from __future__ import annotations

import json
from collections.abc import Mapping

from ..canonical import CanonicalValue, canonical_bytes
from ..version import CONTRACT_VERSION
from ..vocabulary import OpType
from .errors import OpValidationError
from .fields import _is_integer, _is_list
from .model import Entry, Op

_ENVELOPE_KEYS = frozenset({"v", "seq", "op_id", "task", "step", "type", "actor", "cause", "at", "body"})


def encode_entry(entry: Entry) -> dict[str, CanonicalValue]:
    """Return the envelope of ``entry`` as a canonical value."""
    return {
        "v": CONTRACT_VERSION,
        "seq": entry.seq,
        "op_id": entry.op_id,
        "task": entry.op.task,
        "step": entry.op.step,
        "type": entry.op.type.value,
        "actor": entry.op.actor,
        "cause": list(entry.op.cause),
        "at": entry.at,
        "body": entry.op.body,
    }


def decode_entry(envelope: Mapping[str, object]) -> Entry:
    """Rebuild an entry from its envelope.

    Raises:
        OpValidationError: if the envelope has the wrong members, another contract version, an
            unknown op type, an invalid op, or an `op_id` that does not match its content.
    """
    if set(envelope) != _ENVELOPE_KEYS:
        raise OpValidationError(f"an envelope must have exactly the members {sorted(_ENVELOPE_KEYS)}")

    if envelope["v"] != CONTRACT_VERSION or not _is_integer(envelope["v"]):
        raise OpValidationError(f"unsupported contract version {envelope['v']!r}")

    try:
        op_type = OpType(str(envelope["type"]))
    except ValueError as error:
        raise OpValidationError(f"unknown op type {envelope['type']!r}") from error

    op = Op(
        type=op_type,
        task=envelope["task"],  # type: ignore[arg-type]
        step=envelope["step"],  # type: ignore[arg-type]
        actor=envelope["actor"],  # type: ignore[arg-type]
        body=envelope["body"],  # type: ignore[arg-type]
        cause=_cause_of(envelope["cause"]),
    )
    entry = Entry(
        seq=envelope["seq"],  # type: ignore[arg-type]
        at=envelope["at"],  # type: ignore[arg-type]
        op=op,
    )

    if envelope["op_id"] != entry.op_id:
        raise OpValidationError(f"op_id {envelope['op_id']!r} does not match the content of entry {entry.seq}")

    return entry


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


def _cause_of(value: object) -> tuple[str, ...]:
    if not _is_list(value):
        raise OpValidationError(f"cause must be a list, got {value!r}")

    return tuple(value)  # type: ignore[arg-type]


def _object_without_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    members = dict(pairs)

    if len(members) != len(pairs):
        raise OpValidationError("a JSON object in a log line repeats a member")

    return members


def _reject_number(text: str) -> object:
    raise OpValidationError(f"a log line may hold integers only, got {text}")

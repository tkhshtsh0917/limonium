"""Entries as envelopes: the plain values an entry is written as, and reading an entry back from them."""

from __future__ import annotations

from collections.abc import Mapping

from ..canonical import CanonicalValue
from ..version import CONTRACT_VERSION
from ..vocabulary import OpType
from .errors import OpValidationError
from .model import Entry, Op
from .values import is_integer, is_list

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
    _require_envelope(envelope)

    op = Op(
        type=_type_of(envelope),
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


def _require_envelope(envelope: Mapping[str, object]) -> None:
    if set(envelope) != _ENVELOPE_KEYS:
        raise OpValidationError(f"an envelope must have exactly the members {sorted(_ENVELOPE_KEYS)}")

    if envelope["v"] != CONTRACT_VERSION or not is_integer(envelope["v"]):
        raise OpValidationError(f"unsupported contract version {envelope['v']!r}")


def _type_of(envelope: Mapping[str, object]) -> OpType:
    try:
        return OpType(str(envelope["type"]))
    except ValueError as error:
        raise OpValidationError(f"unknown op type {envelope['type']!r}") from error


def _cause_of(value: object) -> tuple[str, ...]:
    if not is_list(value):
        raise OpValidationError(f"cause must be a list, got {value!r}")

    return tuple(value)  # type: ignore[arg-type]

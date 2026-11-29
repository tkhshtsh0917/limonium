"""The state as a canonical value, and the hash that identifies it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from dataclasses import fields, is_dataclass
from typing import cast

from ..canonical import CanonicalValue
from ..hashing import digest_of
from ..version import CONTRACT_VERSION
from .state import State


def state_document(state: State) -> CanonicalValue:
    """Render ``state`` as a canonical value.

    A record becomes an object of its fields, a field without a value is left out, a set becomes a
    list in increasing order, and a table keeps its keys. Two implementations of the contract render
    the same state as the same value.
    """
    return {"v": CONTRACT_VERSION, **_fields_of(state)}


def state_hash(state: State) -> str:
    """Identify ``state`` by the digest of its document."""
    return digest_of(state_document(state))


def _fields_of(record: object) -> dict[str, CanonicalValue]:
    members = ((spec.name, getattr(record, spec.name)) for spec in fields(record))  # type: ignore[arg-type]

    return {name: _plain(value) for name, value in members if value is not None}


def _plain(value: object) -> CanonicalValue:
    if is_dataclass(value):
        return _fields_of(value)

    if isinstance(value, Mapping):
        return {name: _plain(item) for name, item in value.items()}

    if isinstance(value, Set):
        return sorted(cast(Set[str], value))

    if isinstance(value, Sequence) and not isinstance(value, str):
        return [_plain(item) for item in value]

    return cast(CanonicalValue, value)

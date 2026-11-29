"""What the vocabulary says about one type of op: its fields, who may record it, and what makes two ops the same fact."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .choices import ActorKind, OpType


class FieldKind(StrEnum):
    """The shape a field's value must have."""

    DIGEST = "digest"
    TEXT = "text"
    COUNT = "count"
    SCORE = "score"
    TIER = "tier"
    SPAN = "span"
    DIGESTS = "digests"
    TEXTS = "texts"
    CHOICE = "choice"
    RESULTS = "results"
    VALUE = "value"


@dataclass(frozen=True, slots=True)
class Field:
    """One field of an op body. `choices` lists the allowed values of a choice field."""

    name: str
    kind: FieldKind
    required: bool = True
    choices: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class OpSpec:
    """The rules for one op type.

    `identity` names the fields that make two ops the same fact; recording the same fact twice leaves
    one op. `None` marks an event, which is identified by its position in the log and may repeat.
    `rules` names checks that involve more than one field.
    """

    type: OpType
    actors: frozenset[ActorKind]
    fields: tuple[Field, ...] = ()
    identity: tuple[str, ...] | None = None
    actor_in_identity: bool = False
    rules: tuple[str, ...] = ()

"""Ops and log entries: checked against the vocabulary when they are built, immutable afterwards, and identified by what they state."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..canonical import CanonicalValue
from ..hashing import digest_of
from ..vocabulary import OpType, spec_of
from .errors import OpValidationError
from .fields import is_integer
from .rules import RULES
from .validation import check_body, check_envelope_of_op, frozen_value


@dataclass(frozen=True, slots=True)
class Op:
    """Something that happened in a task, stated by an actor.

    `actor` is ``kernel``, ``user``, or a kind followed by a name such as ``policy:model@1``. `cause`
    lists the digests of the ops or blobs this op rests on, in increasing order. `body` holds the
    fields the vocabulary defines for `type`; optional fields are left out, never set to null.

    Raises:
        OpValidationError: if any part does not satisfy the vocabulary.
    """

    type: OpType
    task: str
    step: int
    actor: str
    body: Mapping[str, CanonicalValue]
    cause: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        spec = spec_of(self.type)

        check_envelope_of_op(self, spec)
        check_body(self, spec)

        object.__setattr__(self, "body", frozen_value(self.body))
        object.__setattr__(self, "cause", tuple(self.cause))

        for rule in spec.rules:
            RULES[rule](self)


@dataclass(frozen=True, slots=True)
class Entry:
    """An op at position `seq` of its task's log, recorded at `at` (Unix milliseconds, UTC).

    `op_id` is derived: a fact gets the same identifier wherever it is recorded, an event gets one
    per position.

    Raises:
        OpValidationError: if `seq` is not a positive integer or `at` is negative.
    """

    seq: int
    at: int
    op: Op
    op_id: str = field(init=False)

    def __post_init__(self) -> None:
        if not is_integer(self.seq) or self.seq < 1:
            raise OpValidationError(f"seq must be a positive integer, got {self.seq!r}")

        if not is_integer(self.at) or self.at < 0:
            raise OpValidationError(f"at must be a non-negative integer, got {self.at!r}")

        object.__setattr__(self, "op_id", op_id(self.op, self.seq))


def op_id(op: Op, seq: int) -> str:
    """Identify ``op`` recorded at position ``seq``.

    A fact is identified by its identity fields, so recording it again yields the same identifier.
    An event is identified by its position.
    """
    spec = spec_of(op.type)

    if spec.identity is None:
        return digest_of({"kind": "op", "type": op.type.value, "task": op.task, "seq": seq})

    identity: dict[str, CanonicalValue] = {
        "kind": "op",
        "type": op.type.value,
        "task": op.task,
        "identity": {name: op.body[name] for name in spec.identity},
    }

    if spec.actor_in_identity:
        identity["actor"] = op.actor

    return digest_of(identity)

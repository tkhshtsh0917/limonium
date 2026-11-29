"""Ops: malformed envelopes, causes and positions are rejected."""

from __future__ import annotations

import pytest
from op_examples import CLAIM, POLICY, TASK, digest, example_body, example_op
from ops_setup import AT

from limonium.contract import Entry, Op, OpType, OpValidationError


def build_claim(**changes: object) -> Op:
    arguments: dict[str, object] = {
        "type": OpType.CLAIM_NOTED,
        "task": TASK,
        "step": 1,
        "actor": POLICY,
        "body": example_body(OpType.CLAIM_NOTED),
    }
    arguments.update(changes)

    return Op(**arguments)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "changes",
    [
        {"actor": "kernel"},
        {"actor": "policy"},
        {"actor": "policy:"},
        {"actor": "kernel:1"},
        {"actor": "robot:1"},
        {"actor": 7},
        {"task": ""},
        {"task": 1},
        {"step": -1},
        {"step": True},
        {"step": "1"},
        {"body": [("claim_id", CLAIM)]},
        {"cause": ("not-a-digest",)},
        {"cause": (digest("b"), digest("a"))},
        {"cause": (digest("a"), digest("a"))},
    ],
    ids=[
        "actor that may not state the op",
        "actor kind without a name",
        "actor kind with an empty name",
        "kernel with a name",
        "unknown actor kind",
        "actor that is not a string",
        "empty task",
        "task that is not a string",
        "negative step",
        "boolean step",
        "step that is a string",
        "body that is not an object",
        "cause that is not a digest",
        "causes out of order",
        "repeated cause",
    ],
)
def test_an_op_with_a_malformed_envelope_is_rejected(changes: dict[str, object]) -> None:
    with pytest.raises(OpValidationError):
        build_claim(**changes)


def test_causes_are_kept_in_increasing_order() -> None:
    op = build_claim(cause=[digest("a"), digest("b")])

    assert op.cause == (digest("a"), digest("b"))


@pytest.mark.parametrize(
    ("seq", "at"),
    [(0, AT), (-1, AT), (True, AT), (1.0, AT), (1, -1), (1, False)],
    ids=["zero seq", "negative seq", "boolean seq", "float seq", "negative time", "boolean time"],
)
def test_an_entry_at_an_impossible_position_or_time_is_rejected(seq: int, at: int) -> None:
    with pytest.raises(OpValidationError):
        Entry(seq=seq, at=at, op=example_op(OpType.TASK_SEALED))

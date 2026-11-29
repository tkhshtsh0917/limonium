"""Ops: malformed envelopes, causes and positions are rejected."""

from __future__ import annotations

import pytest
from op_examples import CLAIM, POLICY, TASK, digest, example_body, example_op
from ops_setup import AT

from limonium.contract import Entry, Op, OpType, OpValidationError, decode_entry, encode_entry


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


MALFORMED: list[tuple[str, dict[str, object], str]] = [
    ("actor that may not state the op", {"actor": "kernel"}, "may not state this op"),
    ("actor kind without a name", {"actor": "policy"}, "needs a name"),
    ("actor kind with an empty name", {"actor": "policy:"}, "needs a name"),
    ("kernel with a name", {"actor": "kernel:1"}, "takes no name"),
    ("unknown actor kind", {"actor": "robot:1"}, "unknown actor kind"),
    ("actor that is not a string", {"actor": 7}, "actor must be a string"),
    ("empty task", {"task": ""}, "task must be a non-empty string"),
    ("task that is not a string", {"task": 1}, "task must be a non-empty string"),
    ("negative step", {"step": -1}, "step must be a non-negative integer"),
    ("boolean step", {"step": True}, "step must be a non-negative integer"),
    ("step that is a string", {"step": "1"}, "step must be a non-negative integer"),
    ("body that is a list of pairs", {"body": [("claim_id", CLAIM)]}, "the body must be an object"),
    ("body that is a list of its field names", {"body": ["claim_id", "text"]}, "the body must be an object"),
    ("cause that is not a digest", {"cause": ("not-a-digest",)}, "every item must be a digest"),
    ("causes out of order", {"cause": (digest("b"), digest("a"))}, "distinct and in increasing order"),
    ("repeated cause", {"cause": (digest("a"), digest("a"))}, "distinct and in increasing order"),
]


@pytest.mark.parametrize(
    ("changes", "reason"),
    [(changes, reason) for _, changes, reason in MALFORMED],
    ids=[name for name, _, _ in MALFORMED],
)
def test_an_op_with_a_malformed_envelope_is_rejected_for_what_is_wrong_with_it(
    changes: dict[str, object], reason: str
) -> None:
    with pytest.raises(OpValidationError, match=reason):
        build_claim(**changes)


@pytest.mark.parametrize("version", [1, False], ids=["another version", "a boolean that equals the version"])
def test_an_envelope_of_another_contract_version_is_rejected(version: object) -> None:
    envelope = {**encode_entry(Entry(seq=1, at=AT, op=build_claim())), "v": version}

    with pytest.raises(OpValidationError, match="unsupported contract version"):
        decode_entry(envelope)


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

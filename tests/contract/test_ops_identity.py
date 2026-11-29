"""Ops: what identifies a fact and an event, and that an op cannot be changed."""

from __future__ import annotations

import pytest
from op_examples import KERNEL, TASK, example_body, example_op, op_with, op_without
from ops_setup import AT

from limonium.contract import Entry, Op, OpType, keyed_claim_id, op_id, spec_of

FACTS = [op_type for op_type in OpType if spec_of(op_type).identity is not None]
EVENTS = [op_type for op_type in OpType if spec_of(op_type).identity is None]


@pytest.mark.parametrize("op_type", FACTS)
def test_a_fact_has_one_identifier_wherever_it_is_recorded(op_type: OpType) -> None:
    early = Entry(seq=3, at=AT, op=example_op(op_type, step=1))
    late = Entry(seq=90, at=AT + 5000, op=example_op(op_type, step=8))

    assert early.op_id == late.op_id


@pytest.mark.parametrize("op_type", EVENTS)
def test_an_event_has_one_identifier_per_position(op_type: OpType) -> None:
    op = example_op(op_type)

    assert op_id(op, 3) != op_id(op, 4)
    assert op_id(op, 3) == Entry(seq=3, at=AT, op=op).op_id


def test_a_claim_noted_again_for_another_question_is_the_same_fact() -> None:
    first = example_op(OpType.CLAIM_NOTED)
    again = op_without(OpType.CLAIM_NOTED, "for_question")

    assert op_id(first, 1) == op_id(again, 2)


def test_the_same_judgment_by_another_judge_is_another_fact() -> None:
    body = example_body(OpType.LINK_JUDGED)
    by_model = Op(type=OpType.LINK_JUDGED, task=TASK, step=1, actor="judge:nli@1", body=body)
    by_llm = Op(type=OpType.LINK_JUDGED, task=TASK, step=1, actor="judge:llm@1", body=body)

    assert op_id(by_model, 1) != op_id(by_llm, 1)


def test_the_same_fact_in_another_task_is_another_op() -> None:
    body = example_body(OpType.TEXT_EXTRACTED)
    here = Op(type=OpType.TEXT_EXTRACTED, task="task-1", step=1, actor=KERNEL, body=body)
    there = Op(type=OpType.TEXT_EXTRACTED, task="task-2", step=1, actor=KERNEL, body=body)

    assert op_id(here, 1) != op_id(there, 1)


def test_a_claim_with_a_key_is_identified_by_the_key() -> None:
    key = {"entity": "company", "attribute": "founder"}

    op = op_with(OpType.CLAIM_NOTED, key=key, claim_id=keyed_claim_id(TASK, key))

    assert op.body["claim_id"] == keyed_claim_id(TASK, {"attribute": "founder", "entity": "company"})


def test_an_op_cannot_be_changed_through_the_body_it_was_built_from() -> None:
    body = example_body(OpType.QUERY_RETURNED)
    op = Op(type=OpType.QUERY_RETURNED, task=TASK, step=1, actor=KERNEL, body=body)

    body["wall_ms"] = 99
    body["results"].append({"url": "https://example.org/late"})  # type: ignore[union-attr]

    assert op.body["wall_ms"] == 80
    assert len(op.body["results"]) == 2  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        op.body["wall_ms"] = 0  # type: ignore[index]

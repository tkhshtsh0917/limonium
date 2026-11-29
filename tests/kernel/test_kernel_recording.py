"""The kernel: how ops are recorded."""

from __future__ import annotations

import json

import pytest
from helpers import fields
from kernel_setup import CLAIM, POLICY, START, TASK, note_claim, open_task, types

from limonium.contract import LogInvariantError, OpType, OpValidationError, Violation, state_hash, text_claim_id


def test_opening_a_task_records_it_as_the_first_entry() -> None:
    kernel, ports, _ = open_task()
    (opened,) = kernel.entries()
    config = json.loads(ports.blobs.get(fields(opened.op)["config_hash"]))

    assert (opened.seq, opened.at, opened.op.type) == (1, START, OpType.TASK_OPENED)
    assert config == {"quote_limits": {"min_characters": 12, "max_characters": 400}, "settings": {"note": "test"}}
    assert fields(opened.op)["versions"]["extractor"] == "plain@1"


def test_ops_take_the_next_position_and_the_time_of_the_clock() -> None:
    kernel, _, clock = open_task()

    clock.advance(40)
    note_claim(kernel)
    clock.advance(2)
    kernel.record(OpType.STOP_REQUESTED, POLICY, {})

    assert [(entry.seq, entry.at) for entry in kernel.entries()] == [(1, START), (2, START + 40), (3, START + 42)]


def test_ops_are_recorded_under_the_step_in_progress() -> None:
    kernel, _, _ = open_task()

    note_claim(kernel)
    kernel.next_step()
    kernel.record(OpType.STOP_REQUESTED, POLICY, {})

    assert [entry.op.step for entry in kernel.entries()] == [0, 0, 1]
    assert kernel.step == 1


def test_a_fact_the_task_already_holds_is_not_recorded_again() -> None:
    kernel, _, _ = open_task()

    note_claim(kernel)
    note_claim(kernel)

    assert types(kernel) == [OpType.TASK_OPENED, OpType.CLAIM_NOTED]


def test_an_op_that_breaks_an_invariant_is_refused_and_leaves_no_trace() -> None:
    kernel, _, _ = open_task()
    before = state_hash(kernel.state)

    with pytest.raises(LogInvariantError) as error:
        kernel.record(OpType.CLAIM_RETRACTED, POLICY, {"claim_id": text_claim_id(TASK, CLAIM), "reason_text": "x"})

    assert error.value.code is Violation.UNKNOWN_CLAIM
    assert len(kernel.entries()) == 1
    assert state_hash(kernel.state) == before


def test_a_malformed_op_of_the_kernel_itself_is_an_error() -> None:
    kernel, _, _ = open_task()

    with pytest.raises(OpValidationError):
        kernel.record(OpType.CLAIM_NOTED, POLICY, {"claim_id": text_claim_id(TASK, CLAIM), "text": ""})

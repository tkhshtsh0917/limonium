"""Folding: an op that breaks an invariant is rejected and changes nothing."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from broken_logs import BROKEN_LOGS, supported_claim
from logs import Log
from op_examples import POLICY, TASK, digest

from limonium.contract import Entry, LogInvariantError, Op, OpType, Violation, check, fold, state_hash


def test_a_rejected_op_leaves_the_state_as_it_was() -> None:
    log = Log()
    claim = supported_claim(log)
    before = state_hash(log.state)

    with pytest.raises(LogInvariantError):
        log.judge(claim, digest("9"), "entails")

    assert state_hash(log.state) == before
    assert log.state.seq == len(log.entries)


def test_an_op_that_would_be_rejected_is_rejected_by_the_check_alone() -> None:
    log = Log()
    op = Op(
        type=OpType.CLAIM_RETRACTED, task=TASK, step=0, actor=POLICY, body={"claim_id": digest("9"), "reason_text": "x"}
    )

    with pytest.raises(LogInvariantError) as error:
        check(log.state, op)

    assert error.value.code is Violation.UNKNOWN_CLAIM


@pytest.mark.parametrize(
    ("entries", "code"),
    [(entries, code) for _, entries, code in BROKEN_LOGS],
    ids=[name for name, _, _ in BROKEN_LOGS],
)
def test_a_log_that_breaks_an_invariant_names_it(entries: Callable[[], list[Entry]], code: Violation) -> None:
    with pytest.raises(LogInvariantError) as error:
        fold(entries())

    assert error.value.code is code


def test_every_invariant_has_a_log_that_breaks_it() -> None:
    assert {code for _, _, code in BROKEN_LOGS} == set(Violation)

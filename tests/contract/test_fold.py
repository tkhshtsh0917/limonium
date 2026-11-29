"""Folding: a valid log establishes a state, and every broken invariant is named."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from broken_logs import BROKEN_LOGS, supported_claim
from logs import Log
from op_examples import POLICY, TASK, digest

from limonium.contract import (
    Entry,
    LogInvariantError,
    Op,
    OpType,
    Violation,
    check,
    fold,
    has_fact,
    state_hash,
    text_claim_id,
)

URL = "https://example.org/a"
OTHER_URL = "https://other.example/b"
CLAIM = "The company was founded by X."


def test_folding_a_log_gives_the_state_reached_by_recording_it() -> None:
    log = Log()
    supported_claim(log)

    assert state_hash(fold(log.entries)) == state_hash(log.state)


def test_a_query_return_counts_the_urls_new_to_the_task() -> None:
    log = Log()
    first = log.issue("company founder")
    log.results(first, URL, OTHER_URL)
    second = log.issue("founder of the company")
    log.results(second, OTHER_URL, "https://third.example/c", "https://third.example/c")

    returned = log.state.queries[second].issues[0].returned

    assert returned is not None
    assert (returned.n_results, returned.n_new) == (3, 1)


def test_results_answer_the_issues_of_a_query_in_order() -> None:
    log = Log()
    query = log.issue("company founder")
    log.issue("company founder")
    log.results(query, URL)

    first, second = log.state.queries[query].issues

    assert first.returned is not None
    assert second.returned is None


def test_a_fact_is_held_once_it_is_recorded_and_an_event_never_is() -> None:
    log = Log()
    noted = log.record(OpType.CLAIM_NOTED, POLICY, {"claim_id": text_claim_id(TASK, CLAIM), "text": CLAIM})
    requested = log.record(OpType.STOP_REQUESTED, POLICY, {})

    assert has_fact(log.state, noted.op)
    assert not has_fact(log.state, requested.op)


def test_a_checkpoint_of_the_state_before_it_is_accepted() -> None:
    log = Log()
    supported_claim(log)

    log.checkpoint()
    log.checkpoint()

    assert log.state.seq == len(log.entries)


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

"""Folding: a log establishes a state, entry by entry."""

from __future__ import annotations

from broken_logs import supported_claim
from logs import Log
from op_examples import POLICY, TASK

from limonium.contract import OpType, fold, has_fact, state_hash, text_claim_id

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

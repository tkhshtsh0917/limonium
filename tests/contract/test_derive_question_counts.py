"""Questions: what is counted for a question."""

from __future__ import annotations

from derive_setup import OTHER_URL, URL
from logs import Log

from limonium.contract import QuestionStatus, question_standings


def test_a_question_counts_the_queries_issued_for_it() -> None:
    log = Log()
    question = log.question("Who founded the company?")
    other = log.question("When was it founded?")

    log.issue("company founder", for_question=question)
    log.issue("founder of the company", for_question=question)
    log.issue("unrelated")

    standings = question_standings(log.state)

    assert standings[question].attempts == 2
    assert standings[other].attempts == 0
    assert standings[question].status is QuestionStatus.OPEN


def test_a_question_counts_the_steps_since_a_query_last_brought_something_new() -> None:
    log = Log()
    log.next_step()
    question = log.question("Who founded the company?")

    log.next_step()
    first = log.issue("company founder", for_question=question)
    log.results(first, URL, OTHER_URL)
    log.next_step()
    second = log.issue("founder of the company", for_question=question)
    log.results(second, URL)
    log.next_step()
    log.next_step()
    log.request_stop()

    assert question_standings(log.state)[question].steps_without_progress == 3


def test_a_question_without_progress_counts_from_the_step_it_was_opened() -> None:
    log = Log()
    log.next_step()
    log.next_step()
    question = log.question("Who founded the company?")
    log.next_step()
    log.request_stop()

    assert question_standings(log.state)[question].steps_without_progress == 1

"""Questions: the status of a question follows from how it was closed and from its claims."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_CLAIM, OTHER_URL, URL
from logs import Log

from limonium.contract import QuestionStatus, question_standings


def answered_question(log: Log) -> tuple[str, str]:
    question = log.question("Who founded the company?")
    claim = log.claim(CLAIM, for_question=question)

    log.anchor(claim, log.document(URL, "page"))
    log.close(question, by_claims=[claim])

    return question, claim


def test_a_question_closed_by_citable_claims_is_answered() -> None:
    log = Log()
    question, _ = answered_question(log)

    assert question_standings(log.state)[question].status is QuestionStatus.ANSWERED


def test_an_answered_question_is_unsettled_once_its_claim_is_retracted() -> None:
    log = Log()
    question, claim = answered_question(log)

    log.retract(claim)

    assert question_standings(log.state)[question].status is QuestionStatus.UNSETTLED


def test_an_unsettled_question_can_be_closed_again() -> None:
    log = Log()
    question, claim = answered_question(log)
    replacement = log.claim(OTHER_CLAIM, for_question=question)

    log.retract(claim)
    log.anchor(replacement, log.document(OTHER_URL, "other page"))
    log.close(question, by_claims=[replacement])

    assert question_standings(log.state)[question].status is QuestionStatus.ANSWERED


def test_an_abandoned_question_is_abandoned() -> None:
    log = Log()
    question = log.question("Who founded the company?")

    log.close(question, "abandoned")

    assert question_standings(log.state)[question].status is QuestionStatus.ABANDONED

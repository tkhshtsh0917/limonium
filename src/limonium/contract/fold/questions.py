"""Checking and recording the ops about questions: opening them and closing them."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from ..derive import QuestionStatus, question_standings
from ..ops import Entry, Op
from ..state import Closure, Question, State
from ..vocabulary import OpType, Outcome
from .access import optional_text_of, require_citable, require_claims, require_question, text_of, texts_of
from .violations import LogInvariantError, Violation


def _check_question_opened(state: State, op: Op) -> None:
    require_question(state, optional_text_of(op, "parent"))


def _record_question_opened(state: State, entry: Entry) -> None:
    op = entry.op

    state.questions[text_of(op, "question_id")] = Question(
        text=text_of(op, "text"),
        seq=entry.seq,
        step=op.step,
        parent=optional_text_of(op, "parent"),
    )


def _check_question_closed(state: State, op: Op) -> None:
    question_id = text_of(op, "question_id")

    require_question(state, question_id)
    require_claims(state, texts_of(op, "by_claims"))

    status = question_standings(state)[question_id].status

    if status not in (QuestionStatus.OPEN, QuestionStatus.UNSETTLED):
        raise LogInvariantError(Violation.QUESTION_SETTLED, f"the question {question_id} is {status.value}")

    if op.body["outcome"] == Outcome.ANSWERED:
        require_citable(state, texts_of(op, "by_claims"))


def _record_question_closed(state: State, entry: Entry) -> None:
    op = entry.op
    question_id = text_of(op, "question_id")
    closure = Closure(outcome=text_of(op, "outcome"), seq=entry.seq, by_claims=texts_of(op, "by_claims"))

    state.questions[question_id] = replace(state.questions[question_id], closure=closure)


# Which function checks, and which records, each of the ops this module is about.
CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.QUESTION_OPENED: _check_question_opened,
    OpType.QUESTION_CLOSED: _check_question_closed,
}

RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.QUESTION_OPENED: _record_question_opened,
    OpType.QUESTION_CLOSED: _record_question_closed,
}

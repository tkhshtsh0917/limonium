"""The standing of questions: whether they are settled, and how the search for them is going."""

from __future__ import annotations

from collections import Counter

from ..state import Question, State
from ..vocabulary import Outcome
from .claims import citable_claims
from .standing import QuestionStanding, QuestionStatus

_CLOSED_STATUS = {Outcome.ABANDONED: QuestionStatus.ABANDONED, Outcome.MERGED: QuestionStatus.MERGED}


def question_standings(state: State) -> dict[str, QuestionStanding]:
    """Return the standing of every question of ``state``."""
    citable = citable_claims(state)
    attempts: Counter[str] = Counter()
    last_progress: dict[str, int] = {}

    for query in state.queries.values():
        for issue in query.issues:
            if issue.for_question is None:
                continue

            attempts[issue.for_question] += 1

            if issue.returned is not None and issue.returned.n_new > 0:
                earlier = last_progress.get(issue.for_question, 0)
                last_progress[issue.for_question] = max(earlier, issue.returned.step)

    return {
        question_id: QuestionStanding(
            status=_question_status(question, citable),
            attempts=attempts[question_id],
            steps_without_progress=state.step - max(question.step, last_progress.get(question_id, 0)),
        )
        for question_id, question in state.questions.items()
    }


def _question_status(question: Question, citable: frozenset[str]) -> QuestionStatus:
    closure = question.closure

    if closure is None:
        return QuestionStatus.OPEN

    if closure.outcome != Outcome.ANSWERED:
        return _CLOSED_STATUS[Outcome(closure.outcome)]

    if set(closure.by_claims) <= citable:
        return QuestionStatus.ANSWERED

    return QuestionStatus.UNSETTLED

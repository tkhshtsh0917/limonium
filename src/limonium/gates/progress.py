"""How far a task, and each of its questions, has come: one number that grows with quotes, citable claims and answers."""

from __future__ import annotations

from collections.abc import Sequence

from ..contract import (
    QuestionStatus,
    State,
    Verdict,
    citable_claims,
    live_links,
    question_standings,
)

# What a step forward is worth. Provisional: not measured.
_PER_QUOTE = 1


_PER_CITABLE_CLAIM = 2


_PER_ANSWERED_QUESTION = 4


_DECIDED = (Verdict.ENTAILS, Verdict.CONTRADICTS)


_PENDING = (QuestionStatus.OPEN, QuestionStatus.UNSETTLED)


def progress(state: State) -> int:
    """Return how far a task has come: a number that grows with quotes, citable claims and answered questions.

    The number can fall: a claim that is withdrawn, or a source that changes, takes back what it added.
    """
    standings = question_standings(state)
    answered = [question for question in state.questions if standings[question].status is QuestionStatus.ANSWERED]

    return _worth(state, list(state.claims), answered)


def question_progress(state: State, question_id: str) -> int:
    """Return how far one question has come, counting its claims and those of its parts that are answered."""
    standings = question_standings(state)
    claims = [claim_id for claim_id, claim in state.claims.items() if claim.for_question == question_id]
    answered = [
        part
        for part, question in state.questions.items()
        if question.parent == question_id and standings[part].status is QuestionStatus.ANSWERED
    ]

    return _worth(state, claims, answered)


def _worth(state: State, claims: Sequence[str], answered: Sequence[str]) -> int:
    standing = [claim_id for claim_id in claims if state.claims[claim_id].retracted_at is None]
    quotes = sum(live.verdict in _DECIDED for claim_id in standing for live in live_links(state, claim_id))
    citable = citable_claims(state).intersection(claims)

    return _PER_QUOTE * quotes + _PER_CITABLE_CLAIM * len(citable) + _PER_ANSWERED_QUESTION * len(answered)


def _pending(state: State) -> list[str]:
    """Return the questions still to be settled, in the order they were opened."""
    standings = question_standings(state)

    return [question for question in state.questions if standings[question].status in _PENDING]

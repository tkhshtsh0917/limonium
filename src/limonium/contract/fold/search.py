"""Checking and recording the ops of search: questions, queries, their results and dead ends."""

from __future__ import annotations

from dataclasses import replace

from ..derive import QuestionStatus, question_standings
from ..ops import Entry, Op
from ..state import (
    Closure,
    DeadEnd,
    Issue,
    Query,
    Question,
    Return,
    State,
)
from ..vocabulary import Outcome
from .access import _optional_text, _require_citable, _require_claims, _require_question, _results, _text, _texts
from .violations import LogInvariantError, Violation


def _check_question_opened(state: State, op: Op) -> None:
    _require_question(state, _optional_text(op, "parent"))


def _record_question_opened(state: State, entry: Entry) -> None:
    op = entry.op

    state.questions[_text(op, "question_id")] = Question(
        text=_text(op, "text"),
        seq=entry.seq,
        step=op.step,
        parent=_optional_text(op, "parent"),
    )


def _check_question_closed(state: State, op: Op) -> None:
    question_id = _text(op, "question_id")

    _require_question(state, question_id)
    _require_claims(state, _texts(op, "by_claims"))

    status = question_standings(state)[question_id].status

    if status not in (QuestionStatus.OPEN, QuestionStatus.UNSETTLED):
        raise LogInvariantError(Violation.QUESTION_SETTLED, f"the question {question_id} is {status.value}")

    if op.body["outcome"] == Outcome.ANSWERED:
        _require_citable(state, _texts(op, "by_claims"))


def _record_question_closed(state: State, entry: Entry) -> None:
    op = entry.op
    question_id = _text(op, "question_id")
    closure = Closure(outcome=_text(op, "outcome"), seq=entry.seq, by_claims=_texts(op, "by_claims"))

    state.questions[question_id] = replace(state.questions[question_id], closure=closure)


def _check_query_issued(state: State, op: Op) -> None:
    _require_question(state, _optional_text(op, "for_question"))


def _record_query_issued(state: State, entry: Entry) -> None:
    op = entry.op
    query_id = _text(op, "query_id")
    query = state.queries.get(query_id) or Query(text=_text(op, "text"), tool=_text(op, "tool"))
    issue = Issue(seq=entry.seq, step=op.step, for_question=_optional_text(op, "for_question"))

    state.queries[query_id] = replace(query, issues=(*query.issues, issue))


def _check_query_returned(state: State, op: Op) -> None:
    query = state.queries.get(_text(op, "query_id"))

    if query is None or all(issue.returned is not None for issue in query.issues):
        raise LogInvariantError(
            Violation.NO_QUERY_PENDING, f"no issue of the query {_text(op, 'query_id')} awaits results"
        )

    for result in _results(op):
        if "raw_blob" in result and result["url"] not in state.raws.get(result["raw_blob"], ()):
            raise LogInvariantError(
                Violation.UNKNOWN_BLOB,
                f"the raw blob {result['raw_blob']} was not fetched from {result['url']}",
            )


def _record_query_returned(state: State, entry: Entry) -> None:
    op = entry.op
    query_id = _text(op, "query_id")
    query = state.queries[query_id]
    urls = [result["url"] for result in _results(op)]
    new_urls = set(urls) - state.seen_urls
    returned = Return(seq=entry.seq, step=op.step, n_results=len(urls), n_new=len(new_urls))
    waiting = next(index for index, issue in enumerate(query.issues) if issue.returned is None)
    issues = (*query.issues[:waiting], replace(query.issues[waiting], returned=returned), *query.issues[waiting + 1 :])

    state.queries[query_id] = replace(query, issues=issues)
    state.seen_urls |= new_urls


def _check_dead_end_noted(state: State, op: Op) -> None:
    target = _text(op, "target")

    if target not in state.questions and target not in state.queries:
        raise LogInvariantError(Violation.UNKNOWN_TARGET, f"{target} is neither a question nor a query of this task")


def _record_dead_end_noted(state: State, entry: Entry) -> None:
    state.dead_ends[_text(entry.op, "target")] = DeadEnd(reason_text=_text(entry.op, "reason_text"), seq=entry.seq)

"""Checking and recording the ops of search: queries, their results and dead ends."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from ..ops import Entry, Op
from ..state import DeadEnd, Issue, Query, Return, State
from ..vocabulary import OpType
from .access import optional_text_of, require_question, results_of, text_of
from .violations import LogInvariantError, Violation


def _check_query_issued(state: State, op: Op) -> None:
    require_question(state, optional_text_of(op, "for_question"))


def _record_query_issued(state: State, entry: Entry) -> None:
    op = entry.op
    query_id = text_of(op, "query_id")
    query = state.queries.get(query_id) or Query(text=text_of(op, "text"), tool=text_of(op, "tool"))
    issue = Issue(seq=entry.seq, step=op.step, for_question=optional_text_of(op, "for_question"))

    state.queries[query_id] = replace(query, issues=(*query.issues, issue))


def _check_query_returned(state: State, op: Op) -> None:
    query = state.queries.get(text_of(op, "query_id"))

    if query is None or all(issue.returned is not None for issue in query.issues):
        raise LogInvariantError(
            Violation.NO_QUERY_PENDING, f"no issue of the query {text_of(op, 'query_id')} awaits results"
        )

    for result in results_of(op):
        if "raw_blob" in result and result["url"] not in state.raws.get(result["raw_blob"], ()):
            raise LogInvariantError(
                Violation.UNKNOWN_BLOB,
                f"the raw blob {result['raw_blob']} was not fetched from {result['url']}",
            )


def _record_query_returned(state: State, entry: Entry) -> None:
    op = entry.op
    query_id = text_of(op, "query_id")
    query = state.queries[query_id]
    urls = [result["url"] for result in results_of(op)]
    new_urls = set(urls) - state.seen_urls
    returned = Return(seq=entry.seq, step=op.step, n_results=len(urls), n_new=len(new_urls))
    waiting = next(index for index, issue in enumerate(query.issues) if issue.returned is None)
    issues = (*query.issues[:waiting], replace(query.issues[waiting], returned=returned), *query.issues[waiting + 1 :])

    state.queries[query_id] = replace(query, issues=issues)
    state.seen_urls |= new_urls


def _check_dead_end_noted(state: State, op: Op) -> None:
    target = text_of(op, "target")

    if target not in state.questions and target not in state.queries:
        raise LogInvariantError(Violation.UNKNOWN_TARGET, f"{target} is neither a question nor a query of this task")


def _record_dead_end_noted(state: State, entry: Entry) -> None:
    state.dead_ends[text_of(entry.op, "target")] = DeadEnd(reason_text=text_of(entry.op, "reason_text"), seq=entry.seq)


# Which function checks, and which records, each of the ops this module is about.
CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.QUERY_ISSUED: _check_query_issued,
    OpType.QUERY_RETURNED: _check_query_returned,
    OpType.DEAD_END_NOTED: _check_dead_end_noted,
}

RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.QUERY_ISSUED: _record_query_issued,
    OpType.QUERY_RETURNED: _record_query_returned,
    OpType.DEAD_END_NOTED: _record_dead_end_noted,
}

"""Folding a log into a state, and the invariants every recorded op satisfies.

`check` decides whether an op may be recorded next and `advance` records an entry that passes. The
kernel runs the same check before it commits, so a log that folds is a log the kernel could have
written, and a log that does not fold names the invariant it breaks.

The checks here need the log alone. Whether a span lies inside its text on character boundaries can
be decided only with the text, and is checked where the text is at hand.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from enum import StrEnum
from typing import cast

from .criteria import criteria_from
from .derive import QuestionStatus, citable_claims, equation_stands, question_standings
from .ids import Span, span_id
from .ops import Entry, Op, op_id
from .state import (
    Answer,
    Claim,
    Closure,
    DeadEnd,
    Hypothesis,
    Issue,
    Judgment,
    Lead,
    Link,
    Opening,
    PairJudgment,
    Query,
    Question,
    Relation,
    Resolution,
    Return,
    Revocation,
    Source,
    State,
    state_hash,
)
from .vocabulary import OpType, Origin, Outcome, spec_of


class Violation(StrEnum):
    """The invariants of a log. Each names what an op must not do."""

    EMPTY_LOG = "empty_log"
    NOT_OPENED_FIRST = "not_opened_first"
    OPENED_TWICE = "opened_twice"
    SEQ_GAP = "seq_gap"
    OTHER_TASK = "other_task"
    STEP_WENT_BACK = "step_went_back"
    TASK_SEALED = "task_sealed"
    DUPLICATE_FACT = "duplicate_fact"
    UNKNOWN_SOURCE = "unknown_source"
    UNKNOWN_BLOB = "unknown_blob"
    UNKNOWN_QUESTION = "unknown_question"
    UNKNOWN_CLAIM = "unknown_claim"
    UNKNOWN_LINK = "unknown_link"
    UNKNOWN_TARGET = "unknown_target"
    UNKNOWN_HYPOTHESIS = "unknown_hypothesis"
    SITE_CHANGED = "site_changed"
    SOURCE_NOT_LIVE = "source_not_live"
    CLAIM_RETRACTED = "claim_retracted"
    QUESTION_SETTLED = "question_settled"
    CLAIMS_NOT_CITABLE = "claims_not_citable"
    NO_QUERY_PENDING = "no_query_pending"
    NOTHING_TO_REVOKE = "nothing_to_revoke"
    NOT_A_LEAD = "not_a_lead"
    OWN_TASK_LEAD = "own_task_lead"
    NO_STOP_PENDING = "no_stop_pending"
    ALREADY_ANSWERED = "already_answered"
    CHECKPOINT_MISMATCH = "checkpoint_mismatch"


class LogInvariantError(ValueError):
    """An op may not be recorded at this point of its task's log. `code` names the invariant."""

    def __init__(self, code: Violation, message: str) -> None:
        super().__init__(f"{code.value}: {message}")
        self.code = code


def fold(entries: Iterable[Entry]) -> State:
    """Return the state that the log ``entries`` establishes.

    Raises:
        LogInvariantError: if the log is empty or an entry breaks an invariant.
    """
    remaining = iter(entries)

    try:
        state = begin(next(remaining))
    except StopIteration:
        raise LogInvariantError(Violation.EMPTY_LOG, "a log starts with TASK_OPENED") from None

    for entry in remaining:
        advance(state, entry)

    return state


def begin(entry: Entry) -> State:
    """Return the state of a task whose log holds only ``entry``.

    Raises:
        LogInvariantError: if ``entry`` is not `TASK_OPENED` at position 1.
    """
    op = entry.op

    if entry.seq != 1 or op.type is not OpType.TASK_OPENED:
        raise LogInvariantError(
            Violation.NOT_OPENED_FIRST, f"a log starts with TASK_OPENED at 1, got {op.type} at {entry.seq}"
        )

    opening = Opening(
        question_text=_text(op, "question_text"),
        config_hash=_text(op, "config_hash"),
        seed=_count(op, "seed"),
        criteria=criteria_from(op.body["criteria"]),
        versions=op.body["versions"],
        parent=op.body.get("parent"),
    )

    return State(task=op.task, opening=opening, seq=entry.seq, step=op.step)


def advance(state: State, entry: Entry) -> None:
    """Record ``entry`` in ``state``. A rejected entry leaves the state as it was.

    Raises:
        LogInvariantError: if the entry is not at the next position or its op breaks an invariant.
    """
    if entry.seq != state.seq + 1:
        raise LogInvariantError(Violation.SEQ_GAP, f"expected position {state.seq + 1}, got {entry.seq}")

    check(state, entry.op)

    record = _RECORDS.get(entry.op.type)

    if record is not None:
        record(state, entry)

    if spec_of(entry.op.type).identity is not None:
        state.facts.add(entry.op_id)

    state.seq = entry.seq
    state.step = entry.op.step


def check(state: State, op: Op) -> None:
    """Decide whether ``op`` may be recorded next in the task of ``state``.

    Raises:
        LogInvariantError: naming the invariant that ``op`` breaks.
    """
    if op.task != state.task:
        raise LogInvariantError(Violation.OTHER_TASK, f"the log of {state.task!r} cannot hold an op of {op.task!r}")

    if state.sealed:
        raise LogInvariantError(Violation.TASK_SEALED, "nothing is recorded after TASK_SEALED")

    if op.step < state.step:
        raise LogInvariantError(Violation.STEP_WENT_BACK, f"step {op.step} follows step {state.step}")

    if op.type is OpType.TASK_OPENED:
        raise LogInvariantError(Violation.OPENED_TWICE, "a task is opened once")

    if has_fact(state, op):
        raise LogInvariantError(Violation.DUPLICATE_FACT, f"this {op.type} is already recorded")

    check_op = _CHECKS.get(op.type)

    if check_op is not None:
        check_op(state, op)


def has_fact(state: State, op: Op) -> bool:
    """Tell whether ``op`` states a fact that ``state`` already holds. An event is never held."""
    if spec_of(op.type).identity is None:
        return False

    return op_id(op, state.seq + 1) in state.facts


def _text(op: Op, name: str) -> str:
    return cast(str, op.body[name])


def _optional_text(op: Op, name: str) -> str | None:
    return cast("str | None", op.body.get(name))


def _count(op: Op, name: str) -> int:
    return cast(int, op.body[name])


def _texts(op: Op, name: str) -> tuple[str, ...]:
    return cast("tuple[str, ...]", op.body.get(name, ()))


def _results(op: Op) -> tuple[Mapping[str, str], ...]:
    return cast("tuple[Mapping[str, str], ...]", op.body["results"])


def _span(op: Op) -> Span:
    span = cast("Mapping[str, object]", op.body["span"])

    return Span(cast(str, span["text_blob"]), cast(int, span["start"]), cast(int, span["end"]))


def _pair(op: Op) -> tuple[str, str]:
    return _text(op, "a"), _text(op, "b")


def _require_question(state: State, question_id: str | None) -> None:
    if question_id is not None and question_id not in state.questions:
        raise LogInvariantError(Violation.UNKNOWN_QUESTION, f"no question {question_id} has been opened")


def _require_claims(state: State, claim_ids: Iterable[str]) -> None:
    for claim_id in claim_ids:
        if claim_id not in state.claims:
            raise LogInvariantError(Violation.UNKNOWN_CLAIM, f"no claim {claim_id} has been noted")


def _require_citable(state: State, claim_ids: Iterable[str]) -> None:
    not_citable = sorted(set(claim_ids) - citable_claims(state))

    if not_citable:
        raise LogInvariantError(Violation.CLAIMS_NOT_CITABLE, f"not citable at this point: {not_citable}")


def _check_source_fetched(state: State, op: Op) -> None:
    source = state.sources.get(_text(op, "url"))

    if source is not None and source.site != _text(op, "site"):
        raise LogInvariantError(Violation.SITE_CHANGED, f"{_text(op, 'url')} belongs to the site {source.site!r}")


def _record_source_fetched(state: State, entry: Entry) -> None:
    url, raw_blob = _text(entry.op, "url"), _text(entry.op, "raw_blob")
    urls = state.raws.get(raw_blob, ())

    state.sources.setdefault(url, Source(site=_text(entry.op, "site")))

    if url not in urls:
        state.raws[raw_blob] = (*urls, url)


def _check_text_extracted(state: State, op: Op) -> None:
    if _text(op, "raw_blob") not in state.raws:
        raise LogInvariantError(Violation.UNKNOWN_BLOB, f"the raw blob {_text(op, 'raw_blob')} was not fetched")


def _record_text_extracted(state: State, entry: Entry) -> None:
    raw_blob, text_blob = _text(entry.op, "raw_blob"), _text(entry.op, "text_blob")
    raw_blobs = state.texts.get(text_blob, ())

    if raw_blob not in raw_blobs:
        state.texts[text_blob] = (*raw_blobs, raw_blob)


def _check_source_invalidated(state: State, op: Op) -> None:
    url, old, new = _text(op, "url"), _text(op, "old_raw_blob"), _text(op, "new_raw_blob")
    source = state.sources.get(url)

    if source is None:
        raise LogInvariantError(Violation.UNKNOWN_SOURCE, f"{url} was not fetched")

    if url not in state.raws.get(new, ()):
        raise LogInvariantError(Violation.UNKNOWN_BLOB, f"the raw blob {new} was not fetched from {url}")

    if url not in state.raws.get(old, ()) or old in source.dead:
        raise LogInvariantError(Violation.SOURCE_NOT_LIVE, f"{url} does not serve the raw blob {old}")


def _record_source_invalidated(state: State, entry: Entry) -> None:
    url, old, new = (_text(entry.op, name) for name in ("url", "old_raw_blob", "new_raw_blob"))
    source = state.sources[url]
    dead = (set(source.dead) | {old}) - {new}

    state.sources[url] = replace(source, dead=tuple(sorted(dead)))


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


def _check_claim_noted(state: State, op: Op) -> None:
    _require_question(state, _optional_text(op, "for_question"))


def _record_claim_noted(state: State, entry: Entry) -> None:
    op = entry.op

    state.claims[_text(op, "claim_id")] = Claim(
        text=_text(op, "text"),
        seq=entry.seq,
        key=op.body.get("key"),
        for_question=_optional_text(op, "for_question"),
        as_of=_optional_text(op, "as_of"),
    )


def _check_link_anchored(state: State, op: Op) -> None:
    claim_id = _text(op, "claim_id")

    _require_claims(state, [claim_id])

    if state.claims[claim_id].retracted_at is not None:
        raise LogInvariantError(Violation.CLAIM_RETRACTED, f"the claim {claim_id} was retracted")

    if _span(op).text_blob not in state.texts:
        raise LogInvariantError(Violation.UNKNOWN_BLOB, f"the text blob {_span(op).text_blob} was not extracted")


def _record_link_anchored(state: State, entry: Entry) -> None:
    op = entry.op
    claim_id = _text(op, "claim_id")
    claim = state.claims[claim_id]
    span = _span(op)
    link = Link(
        span=span, span_id=span_id(span), polarity=_text(op, "polarity"), match=_text(op, "match"), seq=entry.seq
    )

    state.claims[claim_id] = replace(claim, links=(*claim.links, link))


def _record_hypothesis_noted(state: State, entry: Entry) -> None:
    op = entry.op

    state.hypotheses[_text(op, "hyp_id")] = Hypothesis(
        text=_text(op, "text"), origin=_text(op, "origin"), seq=entry.seq
    )


def _check_claim_retracted(state: State, op: Op) -> None:
    _require_claims(state, [_text(op, "claim_id")])


def _record_claim_retracted(state: State, entry: Entry) -> None:
    claim_id = _text(entry.op, "claim_id")

    state.claims[claim_id] = replace(state.claims[claim_id], retracted_at=entry.seq)


def _check_link_judged(state: State, op: Op) -> None:
    claim_id = _text(op, "claim_id")

    _require_claims(state, [claim_id])

    if all(link.span_id != _text(op, "span_id") for link in state.claims[claim_id].links):
        raise LogInvariantError(Violation.UNKNOWN_LINK, f"no quote at {_text(op, 'span_id')} is anchored to {claim_id}")


def _record_link_judged(state: State, entry: Entry) -> None:
    op = entry.op
    claim_id = _text(op, "claim_id")
    claim = state.claims[claim_id]
    judgment = Judgment(
        span_id=_text(op, "span_id"), verdict=_text(op, "verdict"), tier=_count(op, "tier"), seq=entry.seq
    )

    state.claims[claim_id] = replace(claim, judgments=(*claim.judgments, judgment))


def _check_pair(state: State, op: Op) -> None:
    _require_claims(state, _pair(op))


def _record_pair_judgment(relation: Relation) -> Callable[[State, Entry], None]:
    def record(state: State, entry: Entry) -> None:
        a, b = _pair(entry.op)

        state.pair_judgments.append(PairJudgment(a, b, relation, tier=_count(entry.op, "tier"), seq=entry.seq))

    return record


def _check_equation_revoked(state: State, op: Op) -> None:
    a, b = _pair(op)

    _require_claims(state, (a, b))

    if not equation_stands(state, a, b):
        raise LogInvariantError(Violation.NOTHING_TO_REVOKE, f"no standing finding equates {a} and {b}")


def _record_equation_revoked(state: State, entry: Entry) -> None:
    a, b = _pair(entry.op)

    state.revocations.append(Revocation(a, b, seq=entry.seq))


def _check_conflict_resolved(state: State, op: Op) -> None:
    _require_claims(state, _texts(op, "claims"))


def _record_conflict_resolved(state: State, entry: Entry) -> None:
    op = entry.op

    state.resolutions.append(Resolution(claims=_texts(op, "claims"), kept=_texts(op, "kept"), seq=entry.seq))


def _record_stop_requested(state: State, entry: Entry) -> None:
    state.stops_requested += 1
    state.stop_pending = True


def _check_stop_vetoed(state: State, op: Op) -> None:
    if not state.stop_pending:
        raise LogInvariantError(Violation.NO_STOP_PENDING, "a veto answers a stop request")


def _record_stop_vetoed(state: State, entry: Entry) -> None:
    state.stops_vetoed += 1
    state.stop_pending = False


def _check_answer_committed(state: State, op: Op) -> None:
    if state.answer is not None:
        raise LogInvariantError(Violation.ALREADY_ANSWERED, "a task commits to one answer")

    _require_citable(state, _texts(op, "cited"))


def _record_answer_committed(state: State, entry: Entry) -> None:
    op = entry.op

    state.answer = Answer(answer_blob=_text(op, "answer_blob"), seq=entry.seq, cited=_texts(op, "cited"))
    state.stop_pending = False


def _check_checkpointed(state: State, op: Op) -> None:
    if _text(op, "state_hash") != state_hash(state):
        raise LogInvariantError(
            Violation.CHECKPOINT_MISMATCH, f"the state before the checkpoint hashes to {state_hash(state)}"
        )


def _record_task_sealed(state: State, entry: Entry) -> None:
    state.sealed = True


def _check_lead_imported(state: State, op: Op) -> None:
    hypothesis = state.hypotheses.get(_text(op, "hyp_id"))

    if _text(op, "from_task") == state.task:
        raise LogInvariantError(Violation.OWN_TASK_LEAD, "a lead comes from another task")

    if hypothesis is None:
        raise LogInvariantError(Violation.UNKNOWN_HYPOTHESIS, f"no hypothesis {_text(op, 'hyp_id')} has been noted")

    if hypothesis.origin != Origin.LEAD:
        raise LogInvariantError(
            Violation.NOT_A_LEAD, f"the hypothesis {_text(op, 'hyp_id')} is {hypothesis.origin}, not a lead"
        )


def _record_lead_imported(state: State, entry: Entry) -> None:
    op = entry.op
    hyp_id = _text(op, "hyp_id")
    hypothesis = state.hypotheses[hyp_id]
    lead = Lead(from_task=_text(op, "from_task"), claim_id=_text(op, "claim_id"), seq=entry.seq)

    state.hypotheses[hyp_id] = replace(hypothesis, leads=(*hypothesis.leads, lead))


_CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.SOURCE_FETCHED: _check_source_fetched,
    OpType.TEXT_EXTRACTED: _check_text_extracted,
    OpType.SOURCE_INVALIDATED: _check_source_invalidated,
    OpType.QUESTION_OPENED: _check_question_opened,
    OpType.QUESTION_CLOSED: _check_question_closed,
    OpType.QUERY_ISSUED: _check_query_issued,
    OpType.QUERY_RETURNED: _check_query_returned,
    OpType.DEAD_END_NOTED: _check_dead_end_noted,
    OpType.CLAIM_NOTED: _check_claim_noted,
    OpType.LINK_ANCHORED: _check_link_anchored,
    OpType.CLAIM_RETRACTED: _check_claim_retracted,
    OpType.LINK_JUDGED: _check_link_judged,
    OpType.CLAIMS_EQUATED: _check_pair,
    OpType.CLAIMS_DISTINGUISHED: _check_pair,
    OpType.EQUATION_REVOKED: _check_equation_revoked,
    OpType.CONFLICT_RESOLVED: _check_conflict_resolved,
    OpType.STOP_VETOED: _check_stop_vetoed,
    OpType.ANSWER_COMMITTED: _check_answer_committed,
    OpType.CHECKPOINTED: _check_checkpointed,
    OpType.LEAD_IMPORTED: _check_lead_imported,
}

# Ops without an entry here leave no trace in the state beyond their position: they are accounted
# for from the log itself.
_RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.SOURCE_FETCHED: _record_source_fetched,
    OpType.TEXT_EXTRACTED: _record_text_extracted,
    OpType.SOURCE_INVALIDATED: _record_source_invalidated,
    OpType.QUESTION_OPENED: _record_question_opened,
    OpType.QUESTION_CLOSED: _record_question_closed,
    OpType.QUERY_ISSUED: _record_query_issued,
    OpType.QUERY_RETURNED: _record_query_returned,
    OpType.DEAD_END_NOTED: _record_dead_end_noted,
    OpType.CLAIM_NOTED: _record_claim_noted,
    OpType.LINK_ANCHORED: _record_link_anchored,
    OpType.HYPOTHESIS_NOTED: _record_hypothesis_noted,
    OpType.CLAIM_RETRACTED: _record_claim_retracted,
    OpType.LINK_JUDGED: _record_link_judged,
    OpType.CLAIMS_EQUATED: _record_pair_judgment(Relation.EQUATED),
    OpType.CLAIMS_DISTINGUISHED: _record_pair_judgment(Relation.DISTINGUISHED),
    OpType.EQUATION_REVOKED: _record_equation_revoked,
    OpType.CONFLICT_RESOLVED: _record_conflict_resolved,
    OpType.STOP_REQUESTED: _record_stop_requested,
    OpType.STOP_VETOED: _record_stop_vetoed,
    OpType.ANSWER_COMMITTED: _record_answer_committed,
    OpType.TASK_SEALED: _record_task_sealed,
    OpType.LEAD_IMPORTED: _record_lead_imported,
}

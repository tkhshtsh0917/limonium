"""Ops: a body that breaks the vocabulary is rejected."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from op_examples import CLAIM, FIRST_CLAIM, SECOND_CLAIM, SPAN, digest, op_with, op_without

from limonium.contract import MAX_SAFE_INTEGER, MAX_SCORE, Op, OpType, OpValidationError


def criteria(**changes: object) -> dict[str, object]:
    return {"required_tier": 2, "min_sources": 1, **changes}


BODY_VIOLATIONS: list[tuple[str, Callable[[], Op]]] = [
    ("unknown field", lambda: op_with(OpType.CLAIM_NOTED, extra=1)),
    ("missing required field", lambda: op_without(OpType.LINK_ANCHORED, "span")),
    ("optional field set to null", lambda: op_with(OpType.QUESTION_OPENED, parent=None)),
    ("optional value set to null", lambda: op_with(OpType.PROPOSAL_REJECTED, detail=None)),
    ("uppercase digest", lambda: op_with(OpType.CHECKPOINTED, state_hash="A" * 64)),
    ("short digest", lambda: op_with(OpType.CHECKPOINTED, state_hash="a" * 63)),
    ("boolean where a count is expected", lambda: op_with(OpType.SOURCE_FETCHED, http_status=True)),
    ("float where a count is expected", lambda: op_with(OpType.SOURCE_FETCHED, wall_ms=1.5)),
    ("negative count", lambda: op_with(OpType.QUERY_RETURNED, wall_ms=-1)),
    ("count beyond the exact range", lambda: op_with(OpType.TASK_OPENED, seed=MAX_SAFE_INTEGER + 1)),
    ("score above the maximum", lambda: op_with(OpType.LINK_JUDGED, score=10_001)),
    ("score that is a float", lambda: op_with(OpType.LINK_JUDGED, score=0.9)),
    ("unknown tier", lambda: op_with(OpType.LINK_JUDGED, tier=3)),
    ("unknown choice", lambda: op_with(OpType.LINK_ANCHORED, polarity="maybe")),
    ("empty text", lambda: op_with(OpType.CLAIM_RETRACTED, reason_text="")),
    ("text with a lone surrogate", lambda: op_with(OpType.CLAIM_RETRACTED, reason_text="\ud800")),
    ("span with an extra member", lambda: op_with(OpType.LINK_ANCHORED, span={**SPAN, "note": "x"})),
    ("span with an empty range", lambda: op_with(OpType.LINK_ANCHORED, span={**SPAN, "end": 10})),
    ("span with a start that is a string", lambda: op_with(OpType.LINK_ANCHORED, span={**SPAN, "start": "10"})),
    ("span with an end that is a string", lambda: op_with(OpType.LINK_ANCHORED, span={**SPAN, "end": "42"})),
    ("span with a boolean start", lambda: op_with(OpType.LINK_ANCHORED, span={**SPAN, "start": True})),
    ("digests out of order", lambda: op_with(OpType.CONFLICT_RESOLVED, claims=[SECOND_CLAIM, FIRST_CLAIM])),
    ("repeated digest", lambda: op_with(OpType.ANSWER_COMMITTED, cited=[CLAIM, CLAIM])),
    ("string where a list is expected", lambda: op_with(OpType.ANSWER_COMMITTED, cited=CLAIM)),
    ("result without a url", lambda: op_with(OpType.QUERY_RETURNED, results=[{"raw_blob": digest("a")}])),
    ("result with an extra member", lambda: op_with(OpType.QUERY_RETURNED, results=[{"url": "u", "rank": 1}])),
    ("value with a float inside", lambda: op_with(OpType.PROPOSAL_REJECTED, detail={"score": 0.5})),
    ("veto without a reason", lambda: op_with(OpType.STOP_VETOED, reasons=[])),
    ("reasons out of order", lambda: op_with(OpType.STOP_VETOED, reasons=["b", "a"])),
    ("reason that is empty", lambda: op_with(OpType.STOP_VETOED, reasons=[""])),
    ("reason that is not a string", lambda: op_with(OpType.STOP_VETOED, reasons=[7])),
    ("pair with the larger claim first", lambda: op_with(OpType.CLAIMS_EQUATED, a=SECOND_CLAIM, b=FIRST_CLAIM)),
    ("pair of one claim", lambda: op_with(OpType.CLAIMS_DISTINGUISHED, a=FIRST_CLAIM, b=FIRST_CLAIM)),
    ("kept claim outside the conflict", lambda: op_with(OpType.CONFLICT_RESOLVED, kept=[digest("9")])),
    ("conflict without a claim", lambda: op_with(OpType.CONFLICT_RESOLVED, claims=[], kept=[])),
    ("answered question without a claim", lambda: op_without(OpType.QUESTION_CLOSED, "by_claims")),
    ("answered question with no claims listed", lambda: op_with(OpType.QUESTION_CLOSED, by_claims=[])),
    ("abandoned question that names claims", lambda: op_with(OpType.QUESTION_CLOSED, outcome="abandoned")),
    ("criteria with an unknown tier", lambda: op_with(OpType.TASK_OPENED, criteria=criteria(required_tier=3))),
    ("criteria that need no source", lambda: op_with(OpType.TASK_OPENED, criteria=criteria(min_sources=0))),
    ("criteria with an extra member", lambda: op_with(OpType.TASK_OPENED, criteria=criteria(note=1))),
    ("criteria that are not an object", lambda: op_with(OpType.TASK_OPENED, criteria=[2, 1])),
    ("anchored quote without a candidate", lambda: op_with(OpType.LINK_ANCHORED, n_candidates=0)),
    ("invalidation by the same content", lambda: op_with(OpType.SOURCE_INVALIDATED, new_raw_blob=digest("a"))),
    ("question_id of another text", lambda: op_with(OpType.QUESTION_OPENED, text="Another question?")),
    ("query_id of another tool", lambda: op_with(OpType.QUERY_ISSUED, tool="other")),
    ("claim_id of another text", lambda: op_with(OpType.CLAIM_NOTED, text="Another claim.")),
    ("claim_id of the text when a key is given", lambda: op_with(OpType.CLAIM_NOTED, key=["x", "y"])),
    ("hyp_id of another text", lambda: op_with(OpType.HYPOTHESIS_NOTED, text="Another guess.")),
]


@pytest.mark.parametrize("build", [build for _, build in BODY_VIOLATIONS], ids=[name for name, _ in BODY_VIOLATIONS])
def test_a_body_that_breaks_the_vocabulary_is_rejected(build: Callable[[], Op]) -> None:
    with pytest.raises(OpValidationError):
        build()


@pytest.mark.parametrize("score", [0, MAX_SCORE], ids=["the lowest", "the highest"])
def test_a_score_may_be_the_lowest_and_the_highest(score: int) -> None:
    assert op_with(OpType.LINK_JUDGED, score=score).body["score"] == score

"""Checking and recording the ops that note claims and hypotheses, anchor quotes and retract claims."""

from __future__ import annotations

from dataclasses import replace

from ..ids import span_id
from ..ops import Entry, Op
from ..state import (
    Claim,
    Hypothesis,
    Link,
    State,
)
from .access import _optional_text, _require_claims, _require_question, _span, _text
from .violations import LogInvariantError, Violation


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

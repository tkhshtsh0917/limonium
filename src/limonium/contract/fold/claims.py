"""Checking and recording the ops that note claims and hypotheses, anchor quotes and retract claims."""

from __future__ import annotations

from dataclasses import replace

from ..ids import span_id
from ..ops import Entry, Op
from ..state import Claim, Hypothesis, Link, State
from .access import optional_text_of, require_claims, require_question, span_of, text_of
from .violations import LogInvariantError, Violation


def check_claim_noted(state: State, op: Op) -> None:
    require_question(state, optional_text_of(op, "for_question"))


def record_claim_noted(state: State, entry: Entry) -> None:
    op = entry.op

    state.claims[text_of(op, "claim_id")] = Claim(
        text=text_of(op, "text"),
        seq=entry.seq,
        key=op.body.get("key"),
        for_question=optional_text_of(op, "for_question"),
        as_of=optional_text_of(op, "as_of"),
    )


def check_link_anchored(state: State, op: Op) -> None:
    claim_id = text_of(op, "claim_id")

    require_claims(state, [claim_id])

    if state.claims[claim_id].retracted_at is not None:
        raise LogInvariantError(Violation.CLAIM_RETRACTED, f"the claim {claim_id} was retracted")

    if span_of(op).text_blob not in state.texts:
        raise LogInvariantError(Violation.UNKNOWN_BLOB, f"the text blob {span_of(op).text_blob} was not extracted")


def record_link_anchored(state: State, entry: Entry) -> None:
    op = entry.op
    claim_id = text_of(op, "claim_id")
    claim = state.claims[claim_id]
    span = span_of(op)
    link = Link(
        span=span, span_id=span_id(span), polarity=text_of(op, "polarity"), match=text_of(op, "match"), seq=entry.seq
    )

    state.claims[claim_id] = replace(claim, links=(*claim.links, link))


def record_hypothesis_noted(state: State, entry: Entry) -> None:
    op = entry.op

    state.hypotheses[text_of(op, "hyp_id")] = Hypothesis(
        text=text_of(op, "text"), origin=text_of(op, "origin"), seq=entry.seq
    )


def check_claim_retracted(state: State, op: Op) -> None:
    require_claims(state, [text_of(op, "claim_id")])


def record_claim_retracted(state: State, entry: Entry) -> None:
    claim_id = text_of(entry.op, "claim_id")

    state.claims[claim_id] = replace(state.claims[claim_id], retracted_at=entry.seq)

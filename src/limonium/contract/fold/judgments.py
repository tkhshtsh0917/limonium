"""Checking and recording the ops of judges: verdicts on quotes, findings on pairs of claims, and rulings."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from ..derive import equation_stands
from ..ops import Entry, Op
from ..state import (
    Judgment,
    PairJudgment,
    Relation,
    Resolution,
    Revocation,
    State,
)
from .access import _count, _pair, _require_claims, _text, _texts
from .violations import LogInvariantError, Violation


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

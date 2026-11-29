"""Checking and recording the ops of judges: verdicts on quotes, findings on pairs of claims, and rulings."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from ..derive import equation_stands
from ..ops import Entry, Op
from ..state import Judgment, PairJudgment, Relation, Resolution, Revocation, State
from ..vocabulary import OpType
from .access import count_of, pair_of, require_claims, text_of, texts_of
from .violations import LogInvariantError, Violation


def _check_link_judged(state: State, op: Op) -> None:
    claim_id = text_of(op, "claim_id")

    require_claims(state, [claim_id])

    if all(link.span_id != text_of(op, "span_id") for link in state.claims[claim_id].links):
        raise LogInvariantError(
            Violation.UNKNOWN_LINK, f"no quote at {text_of(op, 'span_id')} is anchored to {claim_id}"
        )


def _record_link_judged(state: State, entry: Entry) -> None:
    op = entry.op
    claim_id = text_of(op, "claim_id")
    claim = state.claims[claim_id]
    judgment = Judgment(
        span_id=text_of(op, "span_id"), verdict=text_of(op, "verdict"), tier=count_of(op, "tier"), seq=entry.seq
    )

    state.claims[claim_id] = replace(claim, judgments=(*claim.judgments, judgment))


def _check_pair(state: State, op: Op) -> None:
    require_claims(state, pair_of(op))


def _record_pair_judgment(relation: Relation) -> Callable[[State, Entry], None]:
    def record(state: State, entry: Entry) -> None:
        a, b = pair_of(entry.op)

        state.pair_judgments.append(PairJudgment(a, b, relation, tier=count_of(entry.op, "tier"), seq=entry.seq))

    return record


def _check_equation_revoked(state: State, op: Op) -> None:
    a, b = pair_of(op)

    require_claims(state, (a, b))

    if not equation_stands(state, a, b):
        raise LogInvariantError(Violation.NOTHING_TO_REVOKE, f"no standing finding equates {a} and {b}")


def _record_equation_revoked(state: State, entry: Entry) -> None:
    a, b = pair_of(entry.op)

    state.revocations.append(Revocation(a, b, seq=entry.seq))


def _check_conflict_resolved(state: State, op: Op) -> None:
    require_claims(state, texts_of(op, "claims"))


def _record_conflict_resolved(state: State, entry: Entry) -> None:
    op = entry.op

    state.resolutions.append(Resolution(claims=texts_of(op, "claims"), kept=texts_of(op, "kept"), seq=entry.seq))


# Which function checks, and which records, each of the ops this module is about.
CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.LINK_JUDGED: _check_link_judged,
    OpType.CLAIMS_EQUATED: _check_pair,
    OpType.CLAIMS_DISTINGUISHED: _check_pair,
    OpType.EQUATION_REVOKED: _check_equation_revoked,
    OpType.CONFLICT_RESOLVED: _check_conflict_resolved,
}

RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.LINK_JUDGED: _record_link_judged,
    OpType.CLAIMS_EQUATED: _record_pair_judgment(Relation.EQUATED),
    OpType.CLAIMS_DISTINGUISHED: _record_pair_judgment(Relation.DISTINGUISHED),
    OpType.EQUATION_REVOKED: _record_equation_revoked,
    OpType.CONFLICT_RESOLVED: _record_conflict_resolved,
}

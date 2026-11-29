"""Carrying out a request to stop: the answer is committed, or the stop is turned down with its reasons."""

from __future__ import annotations

from ..contract import OpType, citable_claims
from ..gates import CITED_NOT_CITABLE, UNKNOWN_REFERENCE, objections
from ..kernel import KERNEL
from ..parse import Answer
from .turn import Rejected, Turn


def answer(proposal: Answer, turn: Turn) -> None:
    """Record the request to stop, and commit the answer unless something holds it back."""
    kernel = turn.kernel

    kernel.record(OpType.STOP_REQUESTED, turn.actor, {})

    try:
        cited = sorted({turn.claim(reference) for reference in proposal.cites})
    except Rejected:
        kernel.record(OpType.STOP_VETOED, KERNEL, {"reasons": [UNKNOWN_REFERENCE]})
        return

    reasons = [] if citable_claims(kernel.state).issuperset(cited) else [CITED_NOT_CITABLE]

    if turn.may_hold_back():
        # What the model was shown as exhausted, when it chose to stop, holds its answer back no longer.
        reasons += objections(kernel.state, cited, turn.exhausted)

    if reasons:
        kernel.record(OpType.STOP_VETOED, KERNEL, {"reasons": sorted(reasons)})
        return

    answer_blob = kernel.blobs.put(proposal.text.encode("utf-8"))

    kernel.record(OpType.ANSWER_COMMITTED, KERNEL, {"answer_blob": answer_blob, "cited": cited})
    turn.answered = True

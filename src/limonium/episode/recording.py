"""Carrying out what a model states: claims with their quotes, questions, ideas, and what it gives up."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

from ..contract import (
    CanonicalValue,
    OpType,
    Origin,
    Outcome,
    QuoteRejection,
    hypothesis_id,
    norm_v1,
    question_id,
    text_claim_id,
)
from ..parse import Close, DeadEnd, Guess, NewQuestion, Note, Retract, Unparsed
from .harness import QuoteRepeats
from .names import OUTPUT
from .turn import Turn


def reject_unparsed(proposal: Unparsed, turn: Turn) -> None:
    """Record a stretch of output that could not be read."""
    turn.kernel.reject(OUTPUT, proposal.reason, {"fragment": proposal.fragment})


def note_claim(proposal: Note, turn: Turn) -> None:
    """Note a claim, or take up one that is known, and anchor the quotes given for it."""
    claim = turn.claim(proposal.claim) if proposal.claim is not None else _new_claim(proposal, turn)

    if proposal.label is not None:
        turn.labels[proposal.label] = claim

    for quote in proposal.quotes:
        turn.kernel.anchor(claim, quote.text, quote.polarity, _not_found(claim, quote.text, turn))


def _not_found(claim: str, quote: str, turn: Turn) -> QuoteRejection:
    """Return what ``quote`` is rejected for if it is not found: again, when the harness asks and it was not before."""
    if turn.harness.quote_repeats is QuoteRepeats.SAME_REASON:
        return QuoteRejection.NOT_FOUND

    missed = (QuoteRejection.NOT_FOUND.value, QuoteRejection.NOT_FOUND_AGAIN.value)
    details = [
        cast("Mapping[str, str]", entry.op.body["detail"])
        for entry in turn.kernel.entries()
        if entry.op.type is OpType.PROPOSAL_REJECTED and entry.op.body["reason_code"] in missed
    ]
    before = {(detail["claim_id"], norm_v1(detail["quote"])) for detail in details}

    return QuoteRejection.NOT_FOUND_AGAIN if (claim, norm_v1(quote)) in before else QuoteRejection.NOT_FOUND


def _new_claim(proposal: Note, turn: Turn) -> str:
    claim = text_claim_id(turn.kernel.state.task, proposal.text)
    body: dict[str, CanonicalValue] = {"claim_id": claim, "text": proposal.text}

    if proposal.question is not None:
        body["for_question"] = turn.question(proposal.question)

    turn.propose(OpType.CLAIM_NOTED, body)

    return claim


def open_question(proposal: NewQuestion, turn: Turn) -> None:
    """Open a question, on its own or as a part of one that is known."""
    task = turn.kernel.state.task
    body: dict[str, CanonicalValue] = {"question_id": question_id(task, proposal.text), "text": proposal.text}

    if proposal.parent is not None:
        body["parent"] = turn.question(proposal.parent)

    turn.propose(OpType.QUESTION_OPENED, body)


def close_question(proposal: Close, turn: Turn) -> None:
    """Close a question: as answered by the claims given for it, or as given up when there are none."""
    body: dict[str, CanonicalValue] = {"question_id": turn.question(proposal.question)}

    if proposal.claims:
        body["outcome"] = Outcome.ANSWERED.value
        body["by_claims"] = sorted({turn.claim(reference) for reference in proposal.claims})
    else:
        body["outcome"] = Outcome.ABANDONED.value

    turn.propose(OpType.QUESTION_CLOSED, body)


def retract_claim(proposal: Retract, turn: Turn) -> None:
    """Withdraw a claim, with the reason given for it."""
    body: dict[str, CanonicalValue] = {"claim_id": turn.claim(proposal.claim), "reason_text": proposal.reason}

    turn.propose(OpType.CLAIM_RETRACTED, body)


def note_idea(proposal: Guess, turn: Turn) -> None:
    """Note an idea that the model has no source for."""
    body: dict[str, CanonicalValue] = {
        "hyp_id": hypothesis_id(turn.kernel.state.task, proposal.text),
        "text": proposal.text,
        "origin": Origin.PARAMETRIC.value,
    }

    turn.propose(OpType.HYPOTHESIS_NOTED, body)


def note_dead_end(proposal: DeadEnd, turn: Turn) -> None:
    """Note that a question led nowhere, with the reason given for it."""
    body: dict[str, CanonicalValue] = {"target": turn.question(proposal.question), "reason_text": proposal.reason}

    turn.propose(OpType.DEAD_END_NOTED, body)

"""Carrying out what a model states: claims with their quotes, questions, ideas, and what it gives up."""

from __future__ import annotations

from ..contract import CanonicalValue, OpType, Origin, Outcome, hypothesis_id, question_id, text_claim_id
from ..parse import Close, DeadEnd, Guess, NewQuestion, Note, Retract, Unparsed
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
        turn.kernel.anchor(claim, quote.text, quote.polarity)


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

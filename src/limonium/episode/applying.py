"""Which way each kind of proposal is carried out, and what becomes of one that cannot be."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..parse import Answer, Close, DeadEnd, Guess, NewQuestion, Note, Open, Proposal, Retract, Search, Unparsed
from .acting import open_source, search
from .names import AFTER_ANSWER, OUTPUT
from .recording import (
    close_question,
    note_claim,
    note_dead_end,
    note_idea,
    open_question,
    reject_unparsed,
    retract_claim,
)
from .stopping import answer
from .turn import Rejected, Turn

# For each kind of proposal: the kind it is recorded under when it is rejected, and the way it is carried out.
_WAYS: dict[type, tuple[str, Callable[[Any, Turn], None]]] = {
    Note: ("note", note_claim),
    NewQuestion: ("question", open_question),
    Close: ("close", close_question),
    Retract: ("retract", retract_claim),
    Guess: ("hypothesis", note_idea),
    DeadEnd: ("dead_end", note_dead_end),
    Search: ("search", search),
    Open: ("open", open_source),
    Answer: ("answer", answer),
    Unparsed: (OUTPUT, reject_unparsed),
}


def apply(proposal: Proposal, turn: Turn) -> None:
    """Carry out a proposal. One that cannot be carried out, or comes after the answer, is recorded as rejected."""
    kind, carry_out = _WAYS[type(proposal)]

    if turn.answered:
        turn.kernel.reject(kind, AFTER_ANSWER, {})
        return

    try:
        carry_out(proposal, turn)
    except Rejected as rejected:
        turn.kernel.reject(kind, rejected.reason_code, rejected.detail)

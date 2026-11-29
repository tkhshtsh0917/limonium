"""Why a request to stop is turned down, and what holds an answer back apart from its citations."""

from __future__ import annotations

from collections.abc import Collection

from ..contract import (
    ClaimStatus,
    State,
    claim_standings,
)
from .progress import _pending

# Why a request to stop is turned down.
UNKNOWN_REFERENCE = "unknown_reference"


CITED_NOT_CITABLE = "cited_not_citable"


REQUIRED_OPEN = "required_open"


CONFLICT_BLOCKING = "conflict_blocking"


def objections(state: State, cited: Collection[str], exhausted: Collection[str]) -> list[str]:
    """Return what speaks against committing an answer now, apart from the standing of the claims it cites.

    An answer waits while a question the task was opened with is still pending, and while a claim is
    contested on a question that a cited claim belongs to. A question in ``exhausted``, whose search
    has run dry, holds an answer back no longer.
    """
    required = [
        question_id
        for question_id in _pending(state)
        if state.questions[question_id].step == 0
        and state.questions[question_id].parent is not None
        and question_id not in exhausted
    ]

    rests_on = {state.claims[claim_id].for_question for claim_id in cited} - {None, *exhausted}
    standings = claim_standings(state)
    contested = [
        claim_id
        for claim_id, claim in state.claims.items()
        if standings[claim_id].status is ClaimStatus.CONTESTED and claim.for_question in rests_on
    ]

    reasons = []

    if required:
        reasons.append(REQUIRED_OPEN)

    if contested:
        reasons.append(CONFLICT_BLOCKING)

    return reasons

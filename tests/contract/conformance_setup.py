"""Reading the stored logs and what is expected of them: shared by the conformance tests."""

from __future__ import annotations

from golden import CONFORMANCE

from limonium.contract import (
    LOG_ORIGIN,
    Entry,
    State,
    advance,
    begin,
    citable_claims,
    claim_standings,
    extend_head,
    question_standings,
    state_hash,
)

LOGS = CONFORMANCE / "logs"
REJECTED = CONFORMANCE / "rejected"


def expectation_of(entries: list[Entry]) -> dict[str, object]:
    """What a log establishes: its head and the hash of the state after every entry, and the final standings."""
    state = begin(entries[0])
    hashes = [state_hash(state)]
    heads = [extend_head(LOG_ORIGIN, entries[0])]

    for entry in entries[1:]:
        advance(state, entry)
        hashes.append(state_hash(state))
        heads.append(extend_head(heads[-1], entry))

    return {"log_heads": heads, "state_hashes": hashes, **standings_of(state)}


def standings_of(state: State) -> dict[str, object]:
    claims: dict[str, dict[str, object]] = {}

    for claim_id, standing in claim_standings(state).items():
        claims[claim_id] = {"status": standing.status.value}

        if standing.tier is not None:
            claims[claim_id]["tier"] = standing.tier

    questions = {
        question_id: {
            "status": standing.status.value,
            "attempts": standing.attempts,
            "steps_without_progress": standing.steps_without_progress,
        }
        for question_id, standing in question_standings(state).items()
    }

    return {"claims": claims, "citable": sorted(citable_claims(state)), "questions": questions}

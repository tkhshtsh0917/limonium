"""Choosing the quotes a ledger shows for each claim when not all of them fit."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ...contract import (
    ClaimStatus,
    LiveLink,
    Verdict,
    live_links,
)
from ..select import Candidate, greedy, ranked
from .scene import Scene
from .setup import Selection, Setup
from .words import SIGNS

# What a quote weighs when its claim is in dispute or belongs to an open question, and otherwise.
# Provisional: not measured.
_FOCUS_WEIGHT = 4
_WEIGHT = 1


@dataclass(frozen=True, slots=True)
class Quotes:
    """The quotes of a claim that are shown, and how many are not."""

    shown: list[LiveLink]
    hidden: int


def choose_quotes(
    setup: Setup, scene: Scene, claims: Sequence[str], open_questions: Sequence[str], budget: int
) -> dict[str, Quotes]:
    """Choose, within ``budget`` tokens, the quotes to show for each of ``claims``."""
    evidence = {claim: [live for live in live_links(scene.state, claim) if live.verdict in SIGNS] for claim in claims}
    candidates: list[Candidate] = []
    required: list[str] = []

    for claim, lives in evidence.items():
        pending = scene.state.claims[claim].for_question in open_questions
        offered, needed = _offer(setup, scene, claim, lives, pending)
        candidates.extend(offered)
        required.extend(needed)

    if setup.selection is Selection.GREEDY:
        chosen = greedy(candidates, required, budget)
    else:
        chosen = ranked(candidates, budget)

    keys = {candidate.key for candidate in chosen}
    quotes = {}

    for claim, lives in evidence.items():
        shown = [live for live in lives if _key(claim, live) in keys]
        quotes[claim] = Quotes(shown, len(lives) - len(shown))

    return quotes


def _offer(
    setup: Setup, scene: Scene, claim: str, lives: Sequence[LiveLink], pending: bool
) -> tuple[list[Candidate], list[str]]:
    """Return the quotes of a claim as candidates, and the keys of those that have to be shown."""
    status = scene.claims[claim].status
    weight = _FOCUS_WEIGHT if pending or status is ClaimStatus.CONTESTED else _WEIGHT
    first: dict[str, str] = {}
    candidates = []

    for live in lives:
        cost = setup.counter.count(scene.quoted(live))
        candidates.append(Candidate(_key(claim, live), claim, weight, cost, live.link.seq))
        first.setdefault(live.verdict, _key(claim, live))

    if status is ClaimStatus.CONTESTED:
        return candidates, list(first.values())

    if status is ClaimStatus.SUPPORTED and pending and Verdict.ENTAILS in first:
        return candidates, [first[Verdict.ENTAILS]]

    return candidates, []


def _key(claim: str, live: LiveLink) -> str:
    return f"{claim}/{live.link.span_id}/{live.link.polarity}"

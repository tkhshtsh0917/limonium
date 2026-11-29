"""The settled part of a ledger: the questions that are closed, with the claims they were closed by."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, cast

from ...contract import (
    CanonicalValue,
    Entry,
    OpType,
    QuestionStatus,
    Verdict,
    live_links,
)
from ..settled import Carried, settle
from .scene import Scene, section
from .setup import Setup
from .words import CLOSED_WORDS

# How many of the latest answers keep their quotes when the settled part is laid out anew. Provisional: not measured.
_QUOTED_CONCLUSIONS = 2

FULL = "full"
BRIEF = "brief"

Layout = list[tuple[str, str]]


def settled_part(
    setup: Setup, scene: Scene, closed: Sequence[str], fits: Callable[[str], bool]
) -> tuple[str, CanonicalValue | None]:
    """Return the settled part, in a form that fits if there is one, and the memo to find it again by."""
    if not closed:
        return "", None

    def text_of(layout: Layout) -> str:
        return section("Settled", [_conclusion(scene, question, form) for question, form in layout])

    remembered, paid = _remembered(setup, scene.view.entries)
    known = {question for question, _ in remembered}
    compact = _compact(scene, closed)
    carried_on = [*remembered, *((question, FULL) for question in closed if question not in known)]
    carried = None

    if known.issubset(closed):
        before = text_of(remembered)
        carried = Carried(before, text_of(carried_on)[len(before) :], paid)

    choice = settle(carried, text_of(compact), setup.rewrite, setup.uncached_price, setup.counter)
    minimal = [(question, BRIEF) for question in closed]
    options = [
        (choice.text, compact if choice.compacted else carried_on, choice.paid),
        (text_of(compact), compact, 0),
        (text_of(minimal), minimal, 0),
    ]
    text, layout, paid = next((option for option in options if fits(option[0])), options[-1])

    return text, {"paid": paid, "settled": [[question, form] for question, form in layout]}


def _remembered(setup: Setup, entries: Sequence[Entry]) -> tuple[Layout, int]:
    """Return how this renderer laid the settled part out last time, and what carrying it has cost."""
    for entry in reversed(entries):
        body = entry.op.body

        if entry.op.type is OpType.VIEW_RENDERED and body["renderer"] == setup.name:
            memo = cast("dict[str, Any]", body.get("memo", {"settled": [], "paid": 0}))

            return [(question, form) for question, form in memo["settled"]], memo["paid"]

    return [], 0


def _compact(scene: Scene, closed: Sequence[str]) -> Layout:
    """Lay the settled part out anew: the latest answers keep their quotes, the older ones lose them."""
    answered = [question for question in closed if scene.questions[question].status is QuestionStatus.ANSWERED]
    quoted = answered[-_QUOTED_CONCLUSIONS:]

    return [(question, FULL if question in quoted else BRIEF) for question in closed]


def _conclusion(scene: Scene, question: str, form: str) -> str:
    """Return a closed question with the claims it was closed by, and in the full form a quote for each."""
    words = CLOSED_WORDS[scene.questions[question].status]
    lines = [f"{scene.names[question]} ({words}): {scene.state.questions[question].text}"]

    for claim in scene.closing_claims(question):
        lines.append(f"  {scene.names[claim]}: {scene.state.claims[claim].text}")
        support = [live for live in live_links(scene.state, claim) if live.verdict == Verdict.ENTAILS]

        if form == FULL and support:
            lines.append(f"    {scene.quoted(support[0])}")

    return "\n".join(lines)

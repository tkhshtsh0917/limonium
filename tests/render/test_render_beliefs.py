"""Free-form beliefs: the latest notes of another model and the last step stand in for the whole history."""

from __future__ import annotations

from typing import cast

from notes_setup import Counting, noted

from limonium.contract import OpType
from limonium.render import NO_GUIDE, BeliefFreeform

# The second claim is noted without a quote, so it cannot be cited; the first is withdrawn a step later.
CITING = [
    '<search question="q2">Acme Robotics founded</search>',
    '<note question="q2">Hana Mori founded Acme Robotics.<support>founded by Hana Mori in 1999</support></note>'
    '<note question="q2">Acme Robotics builds robots.</note>'
    '<note question="q2">Acme Robotics dates from 1999.<support>Acme Robotics was founded</support></note>',
    '<retract claim="c1">Not what the question asks.</retract>',
    '<search question="q1">Hana Mori born</search>',
]


def _contexts(writer: Counting | None, outputs: list[str] | None = None) -> list[str]:
    episode, ports = noted(writer, outputs=outputs)
    views = [entry.op.body["view_hash"] for entry in episode.kernel.entries() if entry.op.type is OpType.VIEW_RENDERED]

    return [ports.blobs.get(cast(str, view)).decode("utf-8") for view in views]


def test_the_latest_notes_are_shown_under_the_question_and_its_parts() -> None:
    first, second, third, fourth = _contexts(Counting())

    assert "q2: Who founded Acme Robotics?\n\nNotes:\n(no notes yet)\n" in first
    assert "\nNotes:\n1 searches so far; c1 may be cited.\n" in second
    assert "\nNotes:\n2 searches so far; c1 may be cited.\n" in fourth
    assert "Acme Robotics founded</search>" not in fourth


def test_the_claims_that_can_be_cited_are_named_under_the_notes_by_their_numbers_only() -> None:
    first, second, third, fourth = _contexts(Counting())

    assert "\nNotes:\n(no notes yet)\n\nClaims that can be cited now: none\n" in first
    assert "c1 may be cited.\n\nClaims that can be cited now: none\n\nLast step:\n" in second
    assert "c1 may be cited.\n\nClaims that can be cited now: c1\n\nLast step:\n" in third
    assert "\nClaims that can be cited now: c1\n" in fourth and "Hana Mori founded Acme Robotics." not in fourth


def test_a_claim_is_named_for_as_long_as_it_can_be_cited_and_in_the_order_it_was_noted() -> None:
    named = [
        context.split("Claims that can be cited now: ")[1].split("\n")[0] for context in _contexts(Counting(), CITING)
    ]

    assert named == ["none", "none", "c1 c3", "c3"]


def test_without_a_writer_there_are_never_notes() -> None:
    assert all("\nNotes:\n(no notes yet)\n" in context for context in _contexts(None))


def test_the_name_says_how_tokens_are_counted_and_which_guide_is_shown() -> None:
    assert BeliefFreeform().name == "belief_freeform@0+bytes4@1"
    assert BeliefFreeform(guide=NO_GUIDE).name == "belief_freeform@0+bytes4@1+guide:none"

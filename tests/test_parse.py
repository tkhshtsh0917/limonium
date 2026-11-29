"""The parser `tags@1`: elements become proposals in order, and what cannot be read is reported."""

from __future__ import annotations

import pytest

from limonium.contract import Polarity
from limonium.parse import (
    EMPTY,
    MALFORMED,
    MISSING_ATTRIBUTE,
    Answer,
    Close,
    DeadEnd,
    Guess,
    NewQuestion,
    Note,
    Open,
    Proposal,
    Quote,
    Retract,
    Search,
    Unparsed,
    parse,
)

ELEMENTS: list[tuple[str, Proposal]] = [
    ("<search>company founder</search>", Search("company founder")),
    ('<search question="q1">\n  company founder\n</search>', Search("company founder", question="q1")),
    ("<open>https://example.org/a</open>", Open("https://example.org/a")),
    ("<question>When was it founded?</question>", NewQuestion("When was it founded?")),
    ('<question parent="q1">When was it founded?</question>', NewQuestion("When was it founded?", parent="q1")),
    ('<close question="q2" claims="c3 c5"/>', Close("q2", ("c3", "c5"))),
    ('<close question="q2"/>', Close("q2")),
    ('<close question="q2"></close>', Close("q2")),
    ('<retract claim="c3">A later source corrects it.</retract>', Retract("c3", "A later source corrects it.")),
    ("<hypothesis>The founder may be X.</hypothesis>", Guess("The founder may be X.")),
    ('<dead_end question="q2">No source gives a date.</dead_end>', DeadEnd("q2", "No source gives a date.")),
    ("<answer>X founded it.</answer>", Answer("X founded it.")),
    ('<answer cites="c1 n1">X founded it.</answer>', Answer("X founded it.", ("c1", "n1"))),
    ("<note>The company was founded by X.</note>", Note("The company was founded by X.")),
    (
        '<note question="q1" as="n1">The company was founded by X.'
        "<support>founded by X in 1999</support><refute>founded by Y in 2001</refute></note>",
        Note(
            "The company was founded by X.",
            (Quote("founded by X in 1999", Polarity.SUPPORT), Quote("founded by Y in 2001", Polarity.REFUTE)),
            question="q1",
            label="n1",
        ),
    ),
    (
        "<note>The company\n<support>founded by X in 1999</support>\nwas founded by X.</note>",
        Note("The company was founded by X.", (Quote("founded by X in 1999", Polarity.SUPPORT),)),
    ),
    (
        '<note claim="c3"><refute>founded by Y in 2001</refute></note>',
        Note("", (Quote("founded by Y in 2001", Polarity.REFUTE),), claim="c3"),
    ),
]


@pytest.mark.parametrize(("output", "proposal"), ELEMENTS, ids=[output[:40] for output, _ in ELEMENTS])
def test_an_element_is_read_as_the_proposal_it_states(output: str, proposal: Proposal) -> None:
    assert parse(output) == [proposal]


def test_proposals_come_in_the_order_of_the_output_and_other_text_is_ignored() -> None:
    output = "I should look this up.\n<search>company founder</search>\nThen answer.\n<answer>X</answer>\nDone."

    assert parse(output) == [Search("company founder"), Answer("X")]


def test_elements_inside_thinking_are_not_proposals() -> None:
    output = "<think>Maybe <search>company founder</search> first.</think><search>founder of the company</search>"

    assert parse(output) == [Search("founder of the company")]


def test_output_without_elements_proposes_nothing() -> None:
    assert parse("I do not know what to do.") == []


UNREADABLE = [
    ("<search>company founder", MALFORMED),
    ("company founder</search>", MALFORMED),
    ("<support>founded by X in 1999</support>", MALFORMED),
    ("<close/>", MISSING_ATTRIBUTE),
    ("<retract>No longer true.</retract>", MISSING_ATTRIBUTE),
    ("<dead_end>Nothing found.</dead_end>", MISSING_ATTRIBUTE),
    ("<search>  </search>", EMPTY),
    ("<answer></answer>", EMPTY),
    ("<note><support>founded by X in 1999</support></note>", EMPTY),
    ('<retract claim="c3"></retract>', EMPTY),
]


@pytest.mark.parametrize(("output", "reason"), UNREADABLE, ids=[output[:30] for output, _ in UNREADABLE])
def test_what_looks_like_an_element_and_cannot_be_read_is_reported(output: str, reason: str) -> None:
    proposals = parse(output)

    assert [type(proposal) for proposal in proposals][0] is Unparsed
    assert proposals[0].reason == reason  # type: ignore[union-attr]


def test_a_report_keeps_its_place_among_the_proposals() -> None:
    output = "<search>company founder</search> <open>https://example.org/a <answer>X</answer>"

    assert [type(proposal) for proposal in parse(output)] == [Search, Unparsed, Answer]


def test_a_report_quotes_the_start_of_what_could_not_be_read() -> None:
    (report,) = parse("<search>" + "x" * 200)

    assert isinstance(report, Unparsed)
    assert report.fragment == "<search>" + "x" * 72

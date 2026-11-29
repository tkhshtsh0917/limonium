"""The parser: what looks like an element and cannot be read is reported."""

from __future__ import annotations

import pytest

from limonium.parse import EMPTY, MALFORMED, MISSING_ATTRIBUTE, Answer, Search, Unparsed, parse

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

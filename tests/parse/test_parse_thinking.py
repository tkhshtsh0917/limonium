"""The parser: what a model writes while it thinks proposes nothing."""

from __future__ import annotations

from limonium.parse import Search, parse

DRAFT = "Maybe <search>company founder</search> first."
SEARCH = "<search>founder of the company</search>"


def test_elements_inside_thinking_are_not_proposals() -> None:
    assert parse(f"<think>{DRAFT}</think>{SEARCH}") == [Search("founder of the company")]


def test_thinking_that_is_never_closed_runs_to_the_end_of_the_output() -> None:
    assert parse(f"<think>{DRAFT} Or <search>who founded") == []


def test_what_stands_before_thinking_that_is_never_closed_is_still_read() -> None:
    assert parse(f"{SEARCH}<think>{DRAFT}") == [Search("founder of the company")]


def test_thinking_that_was_closed_does_not_close_the_thinking_that_follows_it() -> None:
    assert parse(f"<think>{DRAFT}</think>{SEARCH}<think>{DRAFT}") == [Search("founder of the company")]

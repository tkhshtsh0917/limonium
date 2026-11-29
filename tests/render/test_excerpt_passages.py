"""Excerpts: the passages around the words that were looked for."""

from __future__ import annotations

from excerpt_setup import COUNTER, REACH, ROOM_FOR_ONE, ROOM_FOR_TWO

from limonium.render.excerpt import excerpt


def test_a_text_that_fits_is_shown_whole() -> None:
    text = "x" * 1_000

    assert excerpt(text, ["needle"], 1_000, COUNTER) == text


def test_a_long_text_is_shown_around_the_word_that_was_searched_for() -> None:
    text = "x" * 1_000 + "needle" + "y" * 1_000

    assert excerpt(text, ["needle"], ROOM_FOR_ONE, COUNTER) == f"[...] {text[1_000 - REACH : 1_000 + REACH]} [...]"


def test_a_passage_is_taken_when_it_fits_exactly() -> None:
    text = "x" * 1_000 + "needle" + "y" * 1_000
    passage = f"[...] {text[1_000 - REACH : 1_000 + REACH]} [...]"

    assert excerpt(text, ["needle"], len(passage), COUNTER) == passage
    assert excerpt(text, ["needle"], len(passage) - 1, COUNTER) == f"{'x' * (len(passage) - 7)} [...]"


def test_a_passage_at_the_start_of_the_text_has_no_mark_before_it() -> None:
    text = "needle" + "y" * 2_000

    assert excerpt(text, ["needle"], REACH + 20, COUNTER) == f"{text[:REACH]} [...]"


def test_a_passage_at_the_end_of_the_text_has_no_mark_after_it() -> None:
    text = "x" * 2_000 + "needle"

    assert excerpt(text, ["needle"], REACH + 20, COUNTER) == f"[...] {text[2_000 - REACH :]}"


def test_a_passage_that_runs_just_to_the_end_of_the_text_has_no_mark_after_it() -> None:
    text = "x" * 2_000 + "needle" + "y" * (REACH - 6)

    assert excerpt(text, ["needle"], REACH * 2 + 20, COUNTER) == f"[...] {text[2_000 - REACH :]}"


def test_passages_appear_in_the_order_of_the_text() -> None:
    text = "x" * 1_000 + "second" + "y" * 1_000 + "first" + "z" * 1_000
    shown = excerpt(text, ["first", "second"], ROOM_FOR_TWO, COUNTER)

    assert shown == f"[...] {text[1_000 - REACH : 1_000 + REACH]} [...] {text[2_006 - REACH : 2_006 + REACH]} [...]"

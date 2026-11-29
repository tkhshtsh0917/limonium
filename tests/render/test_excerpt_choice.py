"""Excerpts: which passages are taken when not all of them fit, and which words are looked for."""

from __future__ import annotations

from excerpt_setup import COUNTER, REACH, ROOM_FOR_ONE, ROOM_FOR_TWO

from limonium.render.excerpt import excerpt


def test_the_rarest_word_is_shown_first_when_not_every_passage_fits() -> None:
    text = "x" * 1_000 + "common" + "y" * 1_000 + "common" + "z" * 1_000 + "rare" + "w" * 1_000
    shown = excerpt(text, ["common", "rare"], ROOM_FOR_ONE, COUNTER)

    assert "rare" in shown
    assert "common" not in shown


def test_every_word_gets_a_passage_before_any_word_gets_a_second() -> None:
    text = "".join("x" * 1_000 + word for word in ("first", "first", "second", "second")) + "x" * 1_000
    shown = excerpt(text, ["first", "second"], ROOM_FOR_TWO, COUNTER)

    assert (shown.count("first"), shown.count("second")) == (1, 1)


def test_a_passage_that_does_not_fit_is_skipped_for_one_that_does() -> None:
    text = "x" * 1_000 + "common" + "y" * 5_000 + "rare" + "z" * 100 + "common" + "w" * 1_000
    shown = excerpt(text, ["common", "rare"], ROOM_FOR_ONE + 110, COUNTER)

    # After "rare", the first "common" would be a passage of its own; the second widens the one taken.
    assert shown == f"[...] {text[6_006 - REACH : 6_110 + REACH]} [...]"


def test_passages_that_overlap_are_shown_as_one() -> None:
    text = "x" * 1_000 + "first" + "y" * 100 + "second" + "z" * 1_000

    assert excerpt(text, ["first", "second"], 1_000, COUNTER) == f"[...] {text[1_000 - REACH : 1_105 + REACH]} [...]"


def test_passages_that_touch_are_shown_as_one() -> None:
    text = "x" * 1_000 + "a" + "y" * (2 * REACH - 1) + "b" + "z" * 1_000

    assert excerpt(text, ["a", "b"], 1_000, COUNTER) == f"[...] {text[1_000 - REACH : 1_000 + 3 * REACH]} [...]"


def test_words_are_found_whatever_their_case() -> None:
    text = "x" * 1_000 + "Needle" + "y" * 1_000

    assert "Needle" in excerpt(text, ["NEEDLE"], ROOM_FOR_ONE, COUNTER)


def test_a_word_is_looked_for_as_it_is_written() -> None:
    text = "abc" + "x" * 2_000 + "a.c (1985)" + "y" * 2_000
    shown = excerpt(text, ["a.c", "(1985)"], ROOM_FOR_ONE, COUNTER)

    assert shown == f"[...] {text[2_003 - REACH : 2_007 + REACH]} [...]"


def test_the_same_word_twice_is_one_word() -> None:
    text = ("x" * 1_000 + "needle") * 40

    assert excerpt(text, ["needle", "needle"], 20_000, COUNTER).count("needle") == 32


def test_an_empty_word_is_not_looked_for() -> None:
    text = "x" * 1_000 + "needle" + "y" * 1_000

    assert excerpt(text, ["", "needle"], ROOM_FOR_ONE, COUNTER) == excerpt(text, ["needle"], ROOM_FOR_ONE, COUNTER)
    assert excerpt("x" * 2_000, [""], 500, COUNTER) == f"{'x' * 494} [...]"

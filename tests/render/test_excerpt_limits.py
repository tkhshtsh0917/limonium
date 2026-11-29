"""Excerpts: the beginning as a fallback, and the limits an excerpt keeps."""

from __future__ import annotations

from excerpt_setup import COUNTER, REACH

from limonium.render.excerpt import excerpt


def test_the_beginning_is_shown_when_no_word_occurs() -> None:
    text = "x" * 2_000

    assert excerpt(text, ["needle"], 500, COUNTER) == f"{'x' * 494} [...]"


def test_the_beginning_is_shown_when_there_is_nothing_to_look_for() -> None:
    text = "x" * 2_000

    assert excerpt(text, [], 500, COUNTER) == f"{'x' * 494} [...]"


def test_the_beginning_is_shown_when_not_even_one_passage_fits() -> None:
    text = "x" * 1_000 + "needle" + "y" * 1_000

    assert excerpt(text, ["needle"], 100, COUNTER) == f"{'x' * 94} [...]"


def test_an_excerpt_stays_within_its_allowance() -> None:
    text = ("x" * 300 + "needle") * 40

    for allowance in (0, 5, 6, 7, 100, 491, 492, 493, 5_000):
        shown = excerpt(text, ["needle"], allowance, COUNTER)

        assert len(shown) <= max(allowance, len(" [...]"))


def test_no_more_than_a_fixed_number_of_passages_is_taken() -> None:
    text = ("x" * 1_000 + "needle") * 40

    # All forty passages would fit. Thirty-two are taken, and they cannot be widened.
    assert excerpt(text, ["needle"], 20_000, COUNTER).count("needle") == 32


def test_passages_are_widened_while_the_excerpt_still_fits() -> None:
    text = "x" * 5_000 + "needle" + "y" * 5_000

    assert excerpt(text, ["needle"], 2_000, COUNTER) == f"[...] {text[5_000 - 4 * REACH : 5_000 + 4 * REACH]} [...]"


def test_passages_are_widened_as_far_as_the_text_goes() -> None:
    text = "x" * 300 + "needle" + "y" * 5_000

    assert excerpt(text, ["needle"], 2_000, COUNTER) == f"{text[: 300 + 4 * REACH]} [...]"


def test_passages_are_all_widened_alike() -> None:
    text = "x" * 3_000 + "first" + "y" * 3_000 + "second" + "z" * 3_000
    shown = excerpt(text, ["first", "second"], 2_100, COUNTER)

    assert (
        shown
        == f"[...] {text[3_000 - 2 * REACH : 3_000 + 2 * REACH]} [...] {text[6_005 - 2 * REACH : 6_005 + 2 * REACH]} [...]"
    )

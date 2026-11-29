"""Excerpts: a long document is shown as the passages around the words that were searched for."""

from __future__ import annotations

from limonium.render.excerpt import excerpt, shares


class Characters:
    """Counts a token for every character."""

    name = "characters@test"

    def count(self, text: str) -> int:
        return len(text)


COUNTER = Characters()
REACH = 240
ROOM_FOR_ONE = 2 * REACH + 20
ROOM_FOR_TWO = 4 * REACH + 40


def test_documents_that_all_need_more_get_equal_shares() -> None:
    assert shares([100, 100], 60) == [30, 30]


def test_a_document_that_needs_less_than_its_share_leaves_the_rest_to_the_others() -> None:
    assert shares([10, 100], 60) == [10, 50]
    assert shares([100, 10], 60) == [50, 10]
    assert shares([5, 100, 30], 90) == [5, 55, 30]


def test_documents_that_fit_get_what_they_need() -> None:
    assert shares([10, 20], 60) == [10, 20]


def test_what_cannot_be_shared_equally_goes_to_the_later_documents() -> None:
    assert shares([100, 100, 100], 100) == [33, 33, 34]


def test_no_documents_get_no_shares() -> None:
    assert shares([], 60) == []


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

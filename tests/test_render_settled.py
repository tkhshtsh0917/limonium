"""The settled part: carried on while that is cheaper, rewritten when carrying has cost as much as a rewrite."""

from __future__ import annotations

from limonium.render.settled import Carried, Rewrite, Settled, settle


class Characters:
    """Counts a token for every character, so that the sums in these tests can be read off the texts."""

    name = "characters@test"

    def count(self, text: str) -> int:
        return len(text)


COUNTER = Characters()
# The compact form drops two characters near the start: carrying costs 2 at every step, and a
# rewrite turns the eight characters after the change into new input.
BEFORE = "AAAABBBBBBBB"
COMPACT = "AABBBBBBBB"


def test_a_part_that_cannot_be_carried_on_is_rewritten() -> None:
    assert settle(None, COMPACT, Rewrite.NEVER, 10, COUNTER) == Settled(COMPACT, 0, compacted=True)


def test_always_rewrites() -> None:
    carried = Carried(COMPACT, "", paid=0)

    assert settle(carried, COMPACT, Rewrite.ALWAYS, 10, COUNTER) == Settled(COMPACT, 0, compacted=True)


def test_never_carries_on_and_adds_up_what_carrying_costs() -> None:
    carried = Carried(BEFORE, "", paid=1_000)

    assert settle(carried, COMPACT, Rewrite.NEVER, 10, COUNTER) == Settled(BEFORE, 1_002, compacted=False)


def test_carrying_on_shows_what_was_shown_before_and_what_is_appended() -> None:
    carried = Carried(BEFORE, "CCCC", paid=0)

    assert settle(carried, COMPACT + "CCCC", Rewrite.NEVER, 10, COUNTER) == Settled(BEFORE + "CCCC", 2, compacted=False)


def test_a_compact_form_that_is_longer_costs_nothing_to_do_without() -> None:
    carried = Carried(COMPACT, "", paid=3)

    assert settle(carried, BEFORE, Rewrite.NEVER, 10, COUNTER) == Settled(COMPACT, 3, compacted=False)


def test_break_even_carries_on_while_carrying_has_cost_less_than_a_rewrite() -> None:
    carried = Carried(BEFORE, "", paid=13)

    # A rewrite costs (3 - 1) x 8 = 16. With this step, carrying has cost 15.
    assert settle(carried, COMPACT, Rewrite.BREAK_EVEN, 3, COUNTER) == Settled(BEFORE, 15, compacted=False)


def test_break_even_rewrites_once_carrying_has_cost_as_much_as_a_rewrite() -> None:
    carried = Carried(BEFORE, "", paid=14)

    assert settle(carried, COMPACT, Rewrite.BREAK_EVEN, 3, COUNTER) == Settled(COMPACT, 0, compacted=True)


def test_break_even_does_not_charge_a_rewrite_for_what_is_appended_anyway() -> None:
    # After the change come eight characters and the four appended ones: the rewrite costs (3 - 1) x 8.
    below = Carried(BEFORE, "CCCC", paid=13)
    reached = Carried(BEFORE, "CCCC", paid=14)

    assert not settle(below, COMPACT + "CCCC", Rewrite.BREAK_EVEN, 3, COUNTER).compacted
    assert settle(reached, COMPACT + "CCCC", Rewrite.BREAK_EVEN, 3, COUNTER).compacted


def test_break_even_rewrites_at_once_when_only_what_is_appended_changes() -> None:
    carried = Carried("AAAA", "BBBBBB", paid=0)

    assert settle(carried, "AAAABB", Rewrite.BREAK_EVEN, 10, COUNTER) == Settled("AAAABB", 0, compacted=True)


def test_break_even_leaves_a_part_alone_that_carries_nothing_a_rewrite_would_remove() -> None:
    carried = Carried(COMPACT, "CCCC", paid=0)

    assert settle(carried, COMPACT + "CCCC", Rewrite.BREAK_EVEN, 10, COUNTER) == Settled(
        COMPACT + "CCCC", 0, compacted=False
    )


def test_break_even_rewrites_at_once_when_new_input_costs_no_more_than_cached_input() -> None:
    carried = Carried(BEFORE, "", paid=0)

    assert settle(carried, COMPACT, Rewrite.BREAK_EVEN, 1, COUNTER).compacted

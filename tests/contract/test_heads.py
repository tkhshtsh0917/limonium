"""The head of a log: one digest for the entries up to a position, carried on entry by entry."""

from __future__ import annotations

import hashlib
from dataclasses import replace

import pytest
from stories import story

from limonium.contract import LOG_ORIGIN, entry_line, extend_head, log_head


def test_the_head_of_an_empty_log_is_the_digest_of_the_name_of_the_chain() -> None:
    assert LOG_ORIGIN == hashlib.sha256(b"limonium-log@0\n").hexdigest()
    assert log_head([]) == LOG_ORIGIN


def test_an_entry_moves_the_head_on_by_the_digest_of_the_head_before_and_its_line() -> None:
    first, second = story().entries[:2]
    after_first = hashlib.sha256(bytes.fromhex(LOG_ORIGIN) + entry_line(first)).hexdigest()
    after_second = hashlib.sha256(bytes.fromhex(after_first) + entry_line(second)).hexdigest()

    assert extend_head(LOG_ORIGIN, first) == after_first
    assert log_head([first, second]) == after_second


def test_a_head_is_carried_on_from_any_position_with_the_entries_after_it() -> None:
    entries = story().entries

    for position in range(len(entries) + 1):
        assert log_head(entries[position:], log_head(entries[:position])) == log_head(entries)


def test_logs_that_differ_in_one_entry_or_in_the_order_of_two_have_other_heads() -> None:
    entries = story().entries
    later = [*entries[:-1], replace(entries[-1], at=entries[-1].at + 1)]
    swapped = [*entries[:-2], entries[-1], entries[-2]]

    assert len({log_head(entries), log_head(later), log_head(swapped), log_head(entries[:-1])}) == 4


@pytest.mark.parametrize("head", ["", "0" * 63, "A" * 64, "g" * 64, " " + "0" * 64])
def test_what_is_not_a_digest_is_not_carried_on(head: str) -> None:
    with pytest.raises(ValueError, match="head of a log"):
        extend_head(head, story().entries[0])

    with pytest.raises(ValueError, match="head of a log"):
        log_head([], head)

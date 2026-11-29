"""Stopping: a search that has run dry holds an answer back no longer."""

from __future__ import annotations

from helpers import rendered_again
from stop_setup import ANSWER, FOUNDER, PART, SEARCH, open_episode, take, vetoes

from limonium.gates import NoDetection, RateDetection, WindowDetection
from limonium.render import Ledger

EMPTY_SEARCHES = "".join(f'<search question="q2">nothing {number}</search>' for number in range(3))
RUNNING_DRY = "  The last searches for this question brought little. Try another way to find it, or close it."


def test_a_part_whose_search_has_run_dry_is_shown_as_such_and_holds_nothing_back() -> None:
    episode, _ = open_episode(PART)

    take(episode, f"{SEARCH}{EMPTY_SEARCHES}")
    context = episode.context()
    take(episode, f"{FOUNDER}{ANSWER}")

    assert f": {PART}\n{RUNNING_DRY}\n" in context
    assert context.count(RUNNING_DRY) == 1
    assert vetoes(episode) == []
    assert episode.done


def test_a_search_that_runs_dry_within_a_step_still_holds_the_answer_of_that_step_back() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f"{EMPTY_SEARCHES}{FOUNDER}{ANSWER}")

    assert vetoes(episode) == [["required_open"]]


def test_without_detection_a_part_holds_an_answer_back_however_its_search_goes() -> None:
    episode, _ = open_episode(PART, exhaustion=NoDetection())

    take(episode, f"{SEARCH}{EMPTY_SEARCHES}")
    context = episode.context()
    take(episode, f"{FOUNDER}{ANSWER}")

    assert RUNNING_DRY not in context
    assert vetoes(episode) == [["required_open"]]


def test_a_fork_knows_what_its_context_showed_as_run_dry() -> None:
    episode, _ = open_episode(PART)

    take(episode, f"{SEARCH}{EMPTY_SEARCHES}")
    episode.context()
    fork = episode.fork()
    take(fork, f"{FOUNDER}{ANSWER}")

    assert vetoes(fork) == []
    assert fork.done


def test_the_rate_shows_a_search_as_run_dry_once_three_searches_were_read_and_brought_nothing() -> None:
    episode, _ = open_episode(PART, exhaustion=RateDetection())
    contexts = []

    for number in range(4):
        take(episode, f'<search question="q2">archive {number}</search>')
        contexts.append(episode.context())

    assert [RUNNING_DRY in context for context in contexts] == [False, False, False, True]


def test_a_context_that_shows_a_search_as_run_dry_can_be_rendered_again_from_the_log() -> None:
    episode, ports = open_episode(PART)

    take(episode, f"{SEARCH}{EMPTY_SEARCHES}", FOUNDER)
    episode.context()
    entries = episode.kernel.entries()
    with_detector = rendered_again(entries, ports.blobs, Ledger(), WindowDetection(), max_steps=16)
    without = rendered_again(entries, ports.blobs, Ledger())

    assert all(recorded == again for recorded, again in with_detector)
    assert [recorded == again for recorded, again in without] == [True, False, False]

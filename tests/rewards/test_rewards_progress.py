"""Rewards: what a step earns for progress and for evidence that comes to be quoted."""

from __future__ import annotations

from rewards_setup import FOUNDER, MOVE, OTHER_URL, SEARCH, URL, quantities, run

from limonium import Completion, Fetched
from limonium.gates import progress
from limonium.rewards import Labels

BIRTH = "<note>X was born in Nagoya.<support>X was born in Nagoya in 1960</support></note>"


def test_a_step_earns_what_it_moved_the_task_forward() -> None:
    episode, ports = run(SEARCH, FOUNDER, f'{MOVE}<close question="q1" claims="c1"/>', "Thinking.")
    moved = quantities(episode, ports, "progress")

    assert moved == [0, 3, 3 + 4, 0]
    assert sum(moved) == progress(episode.kernel.state)


def test_a_step_that_takes_progress_back_earns_less_than_nothing() -> None:
    episode, ports = run(SEARCH, FOUNDER, '<retract claim="c1">Not sure.</retract>')

    assert quantities(episode, ports, "progress") == [0, 3, -3]


def test_a_step_earns_each_source_of_the_evidence_that_comes_to_be_quoted() -> None:
    episode, ports = run(f"{SEARCH}<search>who is X</search>", FOUNDER, f"{MOVE}{BIRTH}")

    assert quantities(episode, ports, "evidence", Labels(evidence=[URL])) == [0, 1, 0]
    assert quantities(episode, ports, "evidence", Labels(evidence=[URL, OTHER_URL])) == [0, 1, 1]
    assert quantities(episode, ports, "evidence", Labels(evidence=["https://example.org/elsewhere"])) == [0, 0, 0]
    assert quantities(episode, ports, "evidence") == [0, 0, 0]


def test_evidence_quoted_by_a_withdrawn_claim_is_taken_back() -> None:
    episode, ports = run(SEARCH, FOUNDER, '<retract claim="c1">Not sure.</retract>')

    assert quantities(episode, ports, "evidence", Labels(evidence=[URL])) == [0, 1, -1]


def test_evidence_is_quoted_only_while_its_source_serves_the_text() -> None:
    episode, ports = run(SEARCH, FOUNDER)

    episode.context()
    episode.kernel.record_source(Fetched("corpus@1", URL, "example.org", b"The page was rewritten."))
    episode.step(Completion(text="Thinking.", model="model@1"))

    assert quantities(episode, ports, "evidence", Labels(evidence=[URL])) == [0, 1, -1]


def test_evidence_is_no_longer_quoted_when_only_another_source_still_serves_the_text() -> None:
    episode, ports = run(f"{SEARCH}<search>mirror</search>", FOUNDER)

    episode.context()
    episode.kernel.record_source(Fetched("corpus@1", URL, "example.org", b"The page was rewritten."))
    episode.step(Completion(text="Thinking.", model="model@1"))

    assert quantities(episode, ports, "evidence", Labels(evidence=[URL])) == [0, 1, -1]
    assert quantities(episode, ports, "progress") == [0, 3, 0]

"""Rewards: a reward is the sum of its terms, and a prefix of a log earns the same."""

from __future__ import annotations

from rewards_setup import ANSWER, FOUNDER, MOVE, SEARCH, SHAPED, URL, earned, run

from limonium.accounting import usage
from limonium.contract import OpType
from limonium.rewards import Labels, exact_match, rewards


def test_a_reward_is_the_sum_of_its_terms_and_a_term_its_quantity_times_its_weight() -> None:
    episode, ports = run(SEARCH, f"{FOUNDER}{SEARCH}", '<answer cites="c9">X</answer>', ANSWER)
    labels = Labels(grade=exact_match("X"), evidence=[URL])
    steps = earned(episode, ports, labels=labels)
    costs = [call.cost for call in usage(episode.kernel.entries(), ports.blobs).calls]

    assert [step.quantities for step in steps] == [
        {**NOTHING, "cost": costs[0], "searches": 1},
        {**NOTHING, "cost": costs[1], "searches": 1, "repeated_searches": 1, "progress": 3, "evidence": 1},
        {**NOTHING, "cost": costs[2], "vetoed_stops": 1},
        {**NOTHING, "cost": costs[3], "outcome": 1},
    ]
    assert [step.reward for step in steps] == [
        -costs[0] - 5,
        -costs[1] - 5 - 50 + 30 + 100,
        -costs[2] - 200,
        -costs[3] + 1_000,
    ]
    assert all(step.reward == sum(step.terms.values()) for step in steps)


NOTHING = dict.fromkeys(("outcome", "evidence", "progress", "cost", "searches", "repeated_searches", "vetoed_stops"), 0)


def test_the_rewards_of_a_prefix_are_the_first_rewards_of_the_whole_log() -> None:
    episode, ports = run(SEARCH, f"{FOUNDER}{SEARCH}", '<answer cites="c9">X</answer>', MOVE, ANSWER)
    labels = Labels(grade=exact_match("X"), evidence=[URL])
    entries = episode.kernel.entries()
    whole = rewards(entries, ports.blobs, SHAPED, labels)
    step_ends = [
        position
        for position, entry in enumerate(entries)
        if entry.op.type is OpType.VIEW_RENDERED or position == len(entries) - 1
    ]

    for position in range(1, len(entries) + 1):
        part = rewards(entries[:position], ports.blobs, SHAPED, labels)

        assert part[:-1] == whole[: max(len(part) - 1, 0)]

    for position in step_ends:
        part = rewards(entries[: position + 1], ports.blobs, SHAPED, labels)

        assert part == whole[: len(part)]

    assert len(whole) == 5

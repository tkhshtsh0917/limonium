"""Rewards: what each step earned follows from the log, term by term."""

from __future__ import annotations

from collections.abc import Sequence

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.accounting import Prices, usage
from limonium.contract import Criteria, OpType
from limonium.gates import NoDetection, progress
from limonium.render import AppendOnly
from limonium.rewards import Labels, StepReward, Weights, exact_match, rewards

QUESTION = "Who founded the company?"
URL = "https://example.org/a"
OTHER_URL = "https://example.net/b"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
OTHER_PAGE = "X was born in Nagoya in 1960 and studied engineering."

SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'
MOVE = "<note>It moved to Osaka.<support>moved to Osaka in 2005</support></note>"
BIRTH = "<note>X was born in Nagoya.<support>X was born in Nagoya in 1960</support></note>"
ANSWER = '<answer cites="c1">X</answer>'
SHAPED = Weights(
    outcome=1_000, evidence=100, progress=10, cost=-1, searches=-5, repeated_searches=-50, vetoed_stops=-200
)


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        if query == "company founder":
            return [Fetched(self.name, URL, "example.org", PAGE.encode())]

        if query == "mirror":
            return [Fetched(self.name, "https://example.com/mirror", "example.com", PAGE.encode())]

        if query == "who is X":
            return [Fetched(self.name, OTHER_URL, "example.net", OTHER_PAGE.encode())]

        return []


def run(*outputs: str) -> tuple[Episode, Ports]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(search=Corpus(), renderer=AppendOnly(), exhaustion=NoDetection())
    episode = Episode.open(TaskSpec("task-1", QUESTION, Criteria(0, 1)), ports, harness)

    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))

    return episode, ports


def earned(episode: Episode, ports: Ports, weights: Weights = SHAPED, labels: Labels | None = None) -> list[StepReward]:
    return rewards(episode.kernel.entries(), ports.blobs, weights, labels or Labels())


def quantities(episode: Episode, ports: Ports, term: str, labels: Labels | None = None) -> list[int]:
    return [step.quantities[term] for step in earned(episode, ports, labels=labels)]


def test_every_step_the_model_was_called_in_earns_a_reward() -> None:
    episode, ports = run(SEARCH, FOUNDER, "Thinking.")

    assert [step.step for step in earned(episode, ports)] == [1, 2, 3]


def test_a_step_that_was_only_rendered_earns_nothing_yet() -> None:
    episode, ports = run(SEARCH)

    episode.context()

    assert [step.step for step in earned(episode, ports)] == [1]


def test_unless_told_otherwise_only_the_grade_of_the_answer_counts() -> None:
    episode, ports = run(SEARCH, f"{FOUNDER}{ANSWER}")
    graded = rewards(episode.kernel.entries(), ports.blobs, labels=Labels(grade=exact_match("X")))

    assert Weights() == Weights(
        outcome=1, evidence=0, progress=0, cost=0, searches=0, repeated_searches=0, vetoed_stops=0
    )
    assert [step.reward for step in graded] == [0, 1]
    assert graded[1].terms == {
        "outcome": 1,
        "evidence": 0,
        "progress": 0,
        "cost": 0,
        "searches": 0,
        "repeated_searches": 0,
        "vetoed_stops": 0,
    }


def test_an_answer_is_graded_in_the_step_that_commits_it() -> None:
    episode, ports = run(SEARCH, FOUNDER, ANSWER)

    assert quantities(episode, ports, "outcome", Labels(grade=exact_match("X"))) == [0, 0, 1]
    assert quantities(episode, ports, "outcome", Labels(grade=exact_match("Y"))) == [0, 0, 0]
    assert quantities(episode, ports, "outcome", Labels(grade=len)) == [0, 0, 1]


def test_an_answer_that_was_turned_down_is_not_graded() -> None:
    episode, ports = run('<note>Z founded it.</note><answer cites="c1">X</answer>')

    assert quantities(episode, ports, "outcome", Labels(grade=exact_match("X"))) == [0]


def test_without_a_grader_an_answer_earns_nothing() -> None:
    episode, ports = run(SEARCH, f"{FOUNDER}{ANSWER}")

    assert quantities(episode, ports, "outcome") == [0, 0]


def test_exact_match_compares_answers_once_they_are_normalized() -> None:
    grade = exact_match("X Corporation", "X Corp.")

    assert (grade("ｘ  CORPORATION"), grade("x corp."), grade("X")) == (1, 1, 0)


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


def test_a_step_is_charged_what_its_model_call_cost() -> None:
    episode, ports = run(SEARCH, FOUNDER, "Thinking.")
    calls = usage(episode.kernel.entries(), ports.blobs).calls

    assert quantities(episode, ports, "cost") == [call.cost for call in calls]
    assert [step.terms["cost"] for step in earned(episode, ports)] == [-call.cost for call in calls]


def test_the_cost_follows_the_prices_it_is_computed_with() -> None:
    episode, ports = run(SEARCH, FOUNDER)
    entries = episode.kernel.entries()
    cheap = rewards(entries, ports.blobs, SHAPED, prices=Prices(uncached=2, output=3))

    assert [step.quantities["cost"] for step in cheap] == [
        call.cost for call in usage(entries, ports.blobs, Prices(uncached=2, output=3)).calls
    ]


def test_searches_are_counted_and_those_for_a_query_issued_before_twice() -> None:
    episode, ports = run(f"{SEARCH}<search>who is X</search>", "<search>Company  FOUNDER</search>", "Thinking.")

    assert quantities(episode, ports, "searches") == [2, 1, 0]
    assert quantities(episode, ports, "repeated_searches") == [0, 1, 0]


def test_a_query_issued_twice_in_one_step_is_repeated_once() -> None:
    episode, ports = run(f"{SEARCH}{SEARCH}")

    assert (quantities(episode, ports, "searches"), quantities(episode, ports, "repeated_searches")) == ([2], [1])


def test_a_stop_that_was_turned_down_is_counted() -> None:
    answer = '<answer cites="c1">Z</answer>'
    episode, ports = run(f"<note>Z founded it.</note>{answer}", "Thinking.", f"{answer}{answer}")

    assert quantities(episode, ports, "vetoed_stops") == [1, 0, 2]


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

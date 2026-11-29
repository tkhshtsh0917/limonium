"""Stopping: what the task was opened with, and what is contested, holds an answer back for a while."""

from __future__ import annotations

import json
from collections.abc import Sequence

from helpers import fields, rendered_again

from limonium import (
    Completion,
    Episode,
    Exhaustion,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    TaskSpec,
    TaskView,
)
from limonium.contract import Criteria, OpType, question_id
from limonium.gates import NoDetection, RateDetection, WindowDetection
from limonium.render import Ledger

TASK = "task-1"
QUESTION = "Who founded the company?"
PART = "When was it founded?"
URL = "https://example.org/a"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
RIVAL_PAGE = "Some say the company was founded by Y in 2001, not by X."

SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'
ANSWER = '<answer cites="c1">X</answer>'
EMPTY_SEARCHES = "".join(f'<search question="q2">nothing {number}</search>' for number in range(3))
RUNNING_DRY = "  The last searches for this question brought little. Try another way to find it, or close it."


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        if query == "company founder":
            return [Fetched(self.name, URL, "example.org", PAGE.encode())]

        if query == "founder dispute":
            return [Fetched(self.name, "https://example.com/c", "example.com", RIVAL_PAGE.encode())]

        if query.startswith("archive"):
            return [Fetched(self.name, f"https://example.net/{query[8:]}", "example.net", f"Archive {query}.".encode())]

        return []


def open_episode(
    *parts: str, exhaustion: Exhaustion | None = None, max_steps: int = 16, max_vetoes: int = 2
) -> tuple[Episode, Ports]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec(TASK, QUESTION, Criteria(0, 1), settings={"run": "test"}, parts=parts)
    harness = Harness(
        search=Corpus(),
        renderer=Ledger(),
        max_steps=max_steps,
        max_vetoes=max_vetoes,
        exhaustion=exhaustion or WindowDetection(),
    )

    return Episode.open(spec, ports, harness), ports


def take(episode: Episode, *outputs: str) -> None:
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))


def vetoes(episode: Episode) -> list[list[str]]:
    vetoed = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.STOP_VETOED]

    return [fields(op)["reasons"] for op in vetoed]


def test_the_parts_of_a_task_are_opened_with_it_under_its_question() -> None:
    episode, _ = open_episode(PART)
    _, root, part = episode.kernel.entries()

    assert (part.op.type, part.op.actor, part.op.step) == (OpType.QUESTION_OPENED, "kernel", 0)
    assert fields(part.op) == {
        "question_id": question_id(TASK, PART),
        "text": PART,
        "parent": fields(root.op)["question_id"],
    }


def test_the_limits_of_the_harness_go_on_record_next_to_the_settings_of_the_caller() -> None:
    episode, ports = open_episode(max_steps=7, max_vetoes=3)
    config = json.loads(ports.blobs.get(episode.kernel.state.opening.config_hash))

    assert config["settings"] == {
        "run": "test",
        "harness": {"max_steps": 7, "context_tokens": 8_000, "max_vetoes": 3},
    }


def test_the_detector_goes_on_record_with_the_versions() -> None:
    episode, _ = open_episode()
    versions = fields(episode.kernel.entries()[0].op)["versions"]

    assert versions["exhaustion"] == "window@0+w3"


def test_the_detector_is_asked_as_each_step_begins() -> None:
    class Recording:
        name = "recording@test"

        def __init__(self) -> None:
            self.asked: list[tuple[int, int, int]] = []

        def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
            self.asked.append((step, max_steps, view.state.step))

            return frozenset()

    detector = Recording()
    episode, _ = open_episode(exhaustion=detector, max_steps=7)

    take(episode, SEARCH, FOUNDER)
    episode.context()

    assert detector.asked == [(1, 7, 0), (2, 7, 1), (3, 7, 2)]


def test_a_harness_detects_by_rate_unless_told_otherwise() -> None:
    assert Harness(search=Corpus(), renderer=Ledger()).exhaustion.name == RateDetection().name


def test_an_answer_waits_while_a_part_of_the_task_is_open() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert vetoes(episode) == [["required_open"]]
    assert not episode.done


def test_the_model_is_told_what_holds_its_answer_back() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert episode.context().endswith(
        "The answer was not accepted: a question the task asks is still open (close it with claims, or give it up).\n"
    )


def test_an_answer_goes_through_once_the_part_is_given_up() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f'{FOUNDER}<close question="q2"/>{ANSWER}')

    assert vetoes(episode) == []
    assert episode.done


def test_an_answer_goes_through_once_the_part_is_answered() -> None:
    episode, _ = open_episode(PART)
    year = '<note question="q2" as="n">It was founded in 1999.<support>founded by X in 1999</support></note>'

    take(episode, SEARCH, f'{FOUNDER}{year}<close question="q2" claims="n"/>{ANSWER}')

    assert vetoes(episode) == []
    assert episode.kernel.state.answer is not None


def test_a_contested_claim_on_the_question_holds_an_answer_back() -> None:
    episode, _ = open_episode()
    rival = (
        '<note question="q1">Y founded the company.<support>founded by Y in 2001</support>'
        "<refute>founded by X in 1999</refute></note>"
    )

    take(episode, f"{SEARCH}<search>founder dispute</search>", f"{FOUNDER}{rival}{ANSWER}")

    assert vetoes(episode) == [["conflict_blocking"]]


def test_everything_that_holds_an_answer_back_is_named_in_order() -> None:
    episode, _ = open_episode(PART)
    unsupported = '<note question="q1" as="n">Z founded the company.</note>'
    disputed = '<note claim="c2"><refute>It moved to Osaka in 2005</refute></note>'
    rival = '<note question="q1">It is in Osaka.<support>moved to Osaka in 2005</support></note>'

    take(episode, SEARCH, f'{unsupported}<answer cites="n">Z</answer>', f"{FOUNDER}{rival}", disputed)
    take(episode, '<answer cites="c3">Osaka</answer>')

    assert vetoes(episode) == [["cited_not_citable", "required_open"], ["conflict_blocking", "required_open"]]
    assert episode.context().endswith(
        "The answer was not accepted: a claim on a question it rests on is contested; "
        "a question the task asks is still open (close it with claims, or give it up).\n"
    )


def test_after_two_vetoes_what_is_pending_holds_an_answer_back_no_longer() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}", ANSWER, ANSWER)

    assert vetoes(episode) == [["required_open"], ["required_open"]]
    assert episode.done


def test_how_often_an_answer_is_held_back_is_up_to_the_harness() -> None:
    episode, _ = open_episode(PART, max_vetoes=0)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert vetoes(episode) == []


def test_a_claim_that_cannot_be_cited_is_turned_down_however_often() -> None:
    episode, _ = open_episode()
    answer = '<answer cites="c1">Z</answer>'

    take(episode, f"<note>Z founded the company.</note>{answer}", answer, answer)

    assert vetoes(episode) == [["cited_not_citable"]] * 3
    assert not episode.done


def test_the_last_step_lets_an_answer_through_whatever_is_pending() -> None:
    episode, _ = open_episode(PART, max_steps=2)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert vetoes(episode) == []
    assert episode.kernel.state.answer is not None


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

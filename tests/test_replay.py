"""Replay: what the log and the blobs hold is enough to carry a task out again, to the same state and contexts."""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from world import ACME, drive, open_task, scripted

from limonium import (
    Completion,
    Episode,
    Fetched,
    Harness,
    Kernel,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Rendered,
    TaskSpec,
    TaskView,
)
from limonium.contract import CanonicalValue, Criteria, OpType, QuoteLimits, digest_of, state_hash
from limonium.gates import WindowDetection
from limonium.render import AppendOnly, Ledger
from limonium.replay import ReplayError, replay

QUESTION = "Who founded Acme Robotics?"
SEARCH = '<search question="q1">Acme Robotics founded</search>'
FOUNDER = '<note question="q1">Hana Mori founded it.<support>founded by Hana Mori in 1999</support></note>'
ANSWER = '<answer cites="c1">Hana Mori</answer>'
OUTPUTS = [
    f"I look it up.\n{SEARCH}",
    f'<open>{ACME}</open><open>https://nowhere.example/</open>{FOUNDER}<question parent="q1">When?</question>',
    '<answer cites="c9">Hana Mori</answer><search>nothing like this</search>',
    ANSWER,
]


def ops(entries: object) -> list[object]:
    return [entry.op for entry in entries]  # type: ignore[attr-defined]


def test_a_replay_writes_the_log_again_op_for_op() -> None:
    episode, ports = open_task(QUESTION)

    drive(episode, scripted(OUTPUTS))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())
    assert state_hash(again.kernel.state) == state_hash(episode.kernel.state)
    assert again.done


def test_a_replay_needs_neither_the_model_nor_the_tools() -> None:
    episode, ports = open_task(QUESTION)

    drive(episode, scripted(OUTPUTS))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())
    rejected = [
        entry.op.body["reason_code"] for entry in again.kernel.entries() if entry.op.type is OpType.PROPOSAL_REJECTED
    ]

    assert rejected == ["source_not_found"]
    assert again.kernel.state.answer is not None


def test_a_task_in_progress_is_replayed_up_to_where_it_stands() -> None:
    episode, ports = open_task(QUESTION)

    for output in OUTPUTS[:2]:
        episode.context()
        episode.step(Completion(text=output, model="script@1"))

    stepped = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())
    episode.context()
    shown = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert [len(again.kernel.entries()) for again in (stepped, shown)] == [
        len(episode.kernel.entries()) - 1,
        len(episode.kernel.entries()),
    ]
    assert not shown.done


def test_a_branch_is_replayed_from_its_own_log() -> None:
    episode, ports = open_task(QUESTION)

    for output in OUTPUTS[:2]:
        episode.context()
        episode.step(Completion(text=output, model="script@1"))

    fork = episode.fork()
    drive(fork, scripted([ANSWER]))
    drive(episode, scripted(["Thinking.", ANSWER]))

    assert ops(replay(fork.kernel.entries(), ports.blobs, Ledger(), WindowDetection()).kernel.entries()) == ops(
        fork.kernel.entries()
    )
    assert len(fork.kernel.entries()) != len(episode.kernel.entries())


def test_a_task_that_had_no_tool_to_fetch_with_is_replayed_without_one() -> None:
    episode, ports = open_task(QUESTION, with_library=False)

    drive(episode, scripted([f"{SEARCH}<open>{ACME}</open>", f"{FOUNDER}{ANSWER}"]))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())


def test_a_task_with_parts_and_another_renderer_is_replayed_the_same_way() -> None:
    episode, ports = open_task("Where was the founder born?", QUESTION, renderer=AppendOnly(), max_steps=3)

    drive(episode, scripted([SEARCH, "Thinking.", "Thinking."]))
    again = replay(episode.kernel.entries(), ports.blobs, AppendOnly(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())
    assert again.done
    assert again.kernel.state.answer is None


def test_what_a_task_was_opened_with_and_what_its_tools_reported_is_replayed_as_it_was() -> None:
    class Flaky:
        """A search tool whose second document could not be fetched."""

        name = "flaky@1"

        def search(self, query: str) -> Sequence[Fetched]:
            page = "Acme Robotics was founded by Hana Mori in 1999."

            return [
                Fetched(self.name, ACME, "acme.example", page.encode()),
                Fetched(self.name, "https://gone.example/", "gone.example", b"Not found.", http_status=404),
            ]

    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock(1_764_403_200_000))
    spec = TaskSpec(
        "task-1", QUESTION, Criteria(1, 2), seed=7, quote_limits=QuoteLimits(15, 200), settings={"run": "replayed"}
    )
    episode = Episode.open(spec, ports, Harness(search=Flaky(), renderer=Ledger(), exhaustion=WindowDetection()))

    episode.context()
    episode.step(Completion(text=f"{SEARCH}{FOUNDER}", model="script@1", tokens_in=120, tokens_out=30, wall_ms=900))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())


def test_a_replay_that_renders_another_context_says_at_which_step() -> None:
    class Drifting(Ledger):
        """A renderer that keeps its name and changes what it shows from the second step on."""

        def render(self, view: TaskView, budget: int) -> Rendered:
            rendered = super().render(view, budget)

            return rendered if view.state.step == 0 else Rendered(rendered.text + "!", rendered.tokens, rendered.memo)

    episode, ports = open_task(QUESTION)

    drive(episode, scripted(OUTPUTS))

    with pytest.raises(ReplayError, match="the context of step 2 differs"):
        replay(episode.kernel.entries(), ports.blobs, Drifting(), WindowDetection())


def test_a_replay_that_arrives_at_another_state_says_so() -> None:
    class Shouting:
        """An extractor that keeps the name of the plain one and turns every text into capitals."""

        name = "plain@1"

        def extract(self, raw: bytes) -> bytes:
            return raw.upper()

    episode, ports = open_task(QUESTION, max_steps=1)

    drive(episode, scripted([SEARCH]))

    with pytest.raises(ReplayError, match="arrives at another state"):
        replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection(), Shouting())


def test_what_no_episode_writes_is_not_replayed() -> None:
    episode, ports = open_task(QUESTION, max_steps=1)

    drive(episode, scripted([SEARCH]))
    entries = list(episode.kernel.entries())[:-1]
    kernel = Kernel.resume(Ports(log=MemoryLog(entries), blobs=ports.blobs, clock=ManualClock()))
    judged: dict[str, CanonicalValue] = {
        "role": "judge",
        "model": "nli@1",
        "params_hash": digest_of({}),
        "input_blob": ports.blobs.put(b"Does the passage entail the claim?"),
        "output_blob": ports.blobs.put(b"<search>entails</search>"),
        "tokens_in": 9,
        "tokens_cached": 0,
        "tokens_out": 1,
        "wall_ms": 20,
    }

    kernel.record(OpType.MODEL_CALLED, "kernel", judged)

    with pytest.raises(ReplayError, match="arrives at another state"):
        replay(kernel.entries(), ports.blobs, Ledger(), WindowDetection())


def test_a_replay_with_another_detector_arrives_at_another_state() -> None:
    episode, ports = open_task(QUESTION, max_steps=1)

    drive(episode, scripted([SEARCH]))

    with pytest.raises(ReplayError, match="arrives at another state"):
        replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection(window=2))


def test_a_log_whose_searches_do_not_cover_the_outputs_cannot_be_replayed() -> None:
    episode, ports = open_task(QUESTION)

    drive(episode, scripted(OUTPUTS))
    entries = [entry for entry in episode.kernel.entries() if entry.op.type is not OpType.MODEL_CALLED]
    calls = [entry for entry in episode.kernel.entries() if entry.op.type is OpType.MODEL_CALLED]

    with pytest.raises(ReplayError, match="ended before the log did|no further search"):
        replay([*entries[:3], calls[0], calls[0]], ports.blobs, Ledger(), WindowDetection())

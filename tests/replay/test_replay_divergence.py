"""Replay: a replay that goes another way than its log says where."""

from __future__ import annotations

import pytest
from replay_setup import OUTPUTS, QUESTION, SEARCH
from world import drive, open_task, scripted

from limonium import Kernel, ManualClock, MemoryLog, Ports, Rendered, TaskView
from limonium.contract import CanonicalValue, OpType, digest_of
from limonium.gates import WindowDetection
from limonium.render import Ledger
from limonium.replay import ReplayError, replay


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

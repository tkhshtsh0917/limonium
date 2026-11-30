"""The episode: opening a task, asking for a context, and recording the call that answers it."""

from __future__ import annotations

import pytest
from episode_setup import MODEL, QUESTION, START, Corpus, open_episode, types
from helpers import fields

from limonium import (
    Completion,
    Episode,
    EpisodeError,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Rendered,
    TaskSpec,
    TaskView,
)
from limonium.contract import Criteria, OpType, blob_id


def test_an_episode_opens_with_the_question_of_its_task() -> None:
    episode, _ = open_episode()
    opened, question = episode.kernel.entries()
    versions = fields(opened.op)["versions"]

    assert (question.op.type, question.op.body["text"], question.op.step) == (OpType.QUESTION_OPENED, QUESTION, 0)
    assert (versions["parser"], versions["renderer"]) == ("tags@2", "outline@test")
    assert not episode.done


def test_asking_for_the_context_begins_a_step_and_records_what_was_rendered() -> None:
    episode, ports = open_episode()

    context = episode.context()
    rendered = episode.kernel.entries()[-1].op

    assert (rendered.type, rendered.step, rendered.body["renderer"]) == (OpType.VIEW_RENDERED, 1, "outline@test")
    assert rendered.body["view_hash"] == blob_id(context.encode())
    assert ports.blobs.get(blob_id(context.encode())) == context.encode()
    assert (rendered.body["tokens_est"], rendered.body["budget"]) == (len(context) // 4, 8_000)


def test_a_view_without_a_memo_records_none() -> None:
    episode, _ = open_episode()

    episode.context()

    assert "memo" not in episode.kernel.entries()[-1].op.body


def test_what_a_renderer_wants_to_find_again_is_recorded_with_the_view() -> None:
    class Remembering:
        name = "remembering@test"

        def render(self, view: TaskView, budget: int) -> Rendered:
            return Rendered("context", 2, memo={"entries": len(view.entries)})

    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock(START))
    spec = TaskSpec(task="task-1", question_text=QUESTION, criteria=Criteria(required_tier=0, min_sources=1))
    episode = Episode.open(spec, ports, Harness(search=Corpus(ManualClock(START)), renderer=Remembering()))

    episode.context()

    assert fields(episode.kernel.entries()[-1].op)["memo"] == {"entries": 2}


def test_asking_for_the_context_twice_renders_once() -> None:
    episode, _ = open_episode()

    first = episode.context()
    second = episode.context()

    assert first == second
    assert types(episode).count(OpType.VIEW_RENDERED) == 1


def test_a_step_without_a_context_is_out_of_turn() -> None:
    episode, _ = open_episode()

    with pytest.raises(EpisodeError):
        episode.step(Completion(text="<answer>X</answer>", model=MODEL))


def test_a_step_records_the_call_with_what_went_in_and_what_came_out() -> None:
    episode, ports = open_episode()
    context = episode.context()

    episode.step(Completion(text="Thinking.", model=MODEL, tokens_in=120, tokens_cached=80, tokens_out=30, wall_ms=900))
    call = episode.kernel.entries()[-1].op

    assert (call.type, call.body["model"], call.body["role"]) == (OpType.MODEL_CALLED, MODEL, "policy")
    assert call.body["input_blob"] == blob_id(context.encode())
    assert ports.blobs.get(str(call.body["output_blob"])) == b"Thinking."
    assert (call.body["tokens_in"], call.body["tokens_cached"], call.body["tokens_out"]) == (120, 80, 30)

"""A writer of notes is asked after every step that does not end the task, and what it wrote is recorded."""

from __future__ import annotations

import json
from typing import cast

import pytest
from advice_setup import Sufficiency, Usefulness, advised
from notes_setup import Counting, noted

from limonium import TaskView
from limonium.accounting import usage
from limonium.calls import HELPER, STATE_NOTES, purpose_of
from limonium.episode import HARNESS, STATE_WRITER, Advisers
from limonium.gates import WindowDetection
from limonium.render import BeliefFreeform, Ledger
from limonium.replay import ReplayError, replay
from limonium.replay.notes import recorded_writer


def test_the_writer_writes_after_every_step_but_the_last_and_its_calls_are_billed_apart() -> None:
    writer = Counting()
    episode, ports = noted(writer, Ledger())
    entries = episode.kernel.entries()
    calls = [entry.op for entry in entries if purpose_of(entry) == STATE_NOTES]

    assert writer.steps == [1, 2, 3]
    assert [(call.step, call.body["role"]) for call in calls] == [(1, HELPER), (2, HELPER), (3, HELPER)]
    assert len(usage(entries, ports.blobs).helpers) == 3
    assert json.loads(ports.blobs.get(cast(str, calls[0].body["params_hash"]))) == {"writer": "counting@1"}


def test_the_writer_is_named_in_the_settings_of_the_task_and_only_when_there_is_one() -> None:
    def limits(writer: Counting | None) -> dict[str, object]:
        episode, ports = noted(writer, Ledger())
        config = json.loads(ports.blobs.get(cast(str, episode.kernel.entries()[0].op.body["config_hash"])))

        return cast("dict[str, object]", config["settings"][HARNESS])

    assert limits(Counting())[STATE_WRITER] == "counting@1"
    assert STATE_WRITER not in limits(None)


def test_a_replay_gives_the_recorded_notes_again_and_writes_the_same_log() -> None:
    episode, ports = noted(Counting())
    entries = episode.kernel.entries()
    again = replay(entries, ports.blobs, BeliefFreeform(), WindowDetection()).kernel.entries()

    assert [entry.op for entry in again] == [entry.op for entry in entries]


def test_a_replay_takes_only_the_calls_for_notes_as_notes() -> None:
    episode, ports = advised(1, Advisers(stop=Sufficiency(), search=Usefulness()))
    writer = recorded_writer(episode.kernel.entries(), ports.blobs, "counting@1")

    assert writer is not None

    with pytest.raises(ReplayError):
        writer.write(TaskView(episode.kernel.state, episode.kernel.entries(), ports.blobs))

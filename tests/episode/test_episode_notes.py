"""A writer of notes is asked after every step that does not end the task, and what it wrote is recorded."""

from __future__ import annotations

import json
from typing import cast

from notes_setup import Counting, noted

from limonium.accounting import usage
from limonium.calls import EXTRACTOR
from limonium.contract import OpType
from limonium.episode import HARNESS, STATE_WRITER
from limonium.gates import WindowDetection
from limonium.render import BeliefFreeform, Ledger
from limonium.replay import replay


def test_the_writer_writes_after_every_step_but_the_last_and_its_calls_are_billed_apart() -> None:
    writer = Counting()
    episode, ports = noted(writer, Ledger())
    entries = episode.kernel.entries()
    calls = [
        entry.op for entry in entries if entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == EXTRACTOR
    ]

    assert writer.steps == [1, 2, 3]
    assert [call.step for call in calls] == [1, 2, 3]
    assert len(usage(entries, ports.blobs).helpers) == 3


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

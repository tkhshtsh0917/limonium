"""Stopping: what goes on record when a task is opened, and when the detector is asked."""

from __future__ import annotations

import json

from helpers import fields
from stop_setup import FOUNDER, PART, SEARCH, TASK, Corpus, open_episode, take

from limonium import Harness, TaskView
from limonium.contract import OpType, question_id
from limonium.gates import RateDetection
from limonium.render import Ledger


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

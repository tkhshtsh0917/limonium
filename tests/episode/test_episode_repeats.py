"""A search the task has issued before is carried out again, unless the harness turns repeated searches down."""

from __future__ import annotations

import json
from typing import cast

from world import KeywordSearch, Library, scripted

from limonium import Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, OpType
from limonium.episode import ALREADY_SEARCHED, HARNESS, REPEATS, Harness, Repeats
from limonium.gates import WindowDetection
from limonium.render import Ledger
from limonium.replay import replay

OUTPUTS = [
    '<search question="q1">Acme Robotics founded</search>',
    '<search question="q1">ACME  robotics founded</search><search question="q1">Hana Mori born</search>',
]


def _episode(repeats: Repeats) -> tuple[Episode, Ports]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(
        KeywordSearch(), Ledger(), Library(), len(OUTPUTS) + 1, exhaustion=WindowDetection(), repeats=repeats
    )
    episode = Episode.open(
        TaskSpec("task-1", "Where was the founder of Acme Robotics born?", Criteria(0, 1)), ports, harness
    )

    policy = scripted(OUTPUTS)

    for _ in OUTPUTS:
        episode.step(policy(episode.context()))

    return episode, ports


def _count(episode: Episode, op_type: OpType) -> int:
    return sum(entry.op.type is op_type for entry in episode.kernel.entries())


def test_a_repeated_search_is_carried_out_again_by_default() -> None:
    episode, ports = _episode(Repeats.CARRIED_OUT)
    config = json.loads(ports.blobs.get(cast(str, episode.kernel.entries()[0].op.body["config_hash"])))

    assert _count(episode, OpType.QUERY_ISSUED) == 3 and _count(episode, OpType.PROPOSAL_REJECTED) == 0
    assert REPEATS not in config["settings"][HARNESS]


def test_a_harness_can_turn_a_repeated_search_down_and_the_rest_of_the_output_is_still_carried_out() -> None:
    episode, ports = _episode(Repeats.TURNED_DOWN)
    rejected = [entry.op.body for entry in episode.kernel.entries() if entry.op.type is OpType.PROPOSAL_REJECTED]
    config = json.loads(ports.blobs.get(cast(str, episode.kernel.entries()[0].op.body["config_hash"])))

    assert _count(episode, OpType.QUERY_ISSUED) == 2
    assert [
        (body["kind"], body["reason_code"], dict(cast("dict[str, object]", body["detail"]))) for body in rejected
    ] == [("search", ALREADY_SEARCHED, {"query": "ACME  robotics founded"})]
    assert config["settings"][HARNESS][REPEATS] == "turned_down"
    assert 'Not accepted (search, already_searched): "ACME  robotics founded"' in episode.context()


def test_a_task_that_turned_repeated_searches_down_replays_to_the_same_log() -> None:
    episode, ports = _episode(Repeats.TURNED_DOWN)
    entries = episode.kernel.entries()
    again = replay(entries, ports.blobs, Ledger(), WindowDetection()).kernel.entries()

    assert [entry.op for entry in again] == [entry.op for entry in entries]

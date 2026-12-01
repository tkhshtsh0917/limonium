"""Replay: a task that went on after its process stopped is replayed op for op, wherever it stopped."""

from __future__ import annotations

from dataclasses import replace

import pytest
from resume_setup import drive, first_step_begins, resumed, stopped_at, whole_length

from limonium.calls import is_policy_call
from limonium.contract import Op, OpType
from limonium.gates import WindowDetection
from limonium.render import BeliefFreeform
from limonium.replay import ReplayError, replay


def _ops(entries: object) -> list[Op]:
    return [entry.op for entry in entries]  # type: ignore[attr-defined]


def test_a_task_that_stopped_after_any_entry_and_went_on_is_replayed_op_for_op() -> None:
    for last in range(first_step_begins(), whole_length()):
        entries, ports = stopped_at(last)
        episode = resumed(entries, ports)
        drive(episode)
        written = episode.kernel.entries()
        again = replay(written, ports.blobs, BeliefFreeform(), WindowDetection()).kernel.entries()

        assert _ops(again) == _ops(written), last


def test_a_task_that_stopped_twice_is_replayed_op_for_op() -> None:
    entries, ports = stopped_at(9)
    first = resumed(entries, ports)
    middle = [*first.kernel.entries()]
    later = resumed(middle, ports)
    drive(later)
    written = later.kernel.entries()

    assert sum(entry.op.type is OpType.RUN_RESUMED for entry in written) == 2
    assert _ops(replay(written, ports.blobs, BeliefFreeform(), WindowDetection()).kernel.entries()) == _ops(written)


def test_a_log_whose_continuation_does_not_follow_from_where_it_stopped_is_found() -> None:
    whole, _ = stopped_at(10**6)
    issued = next(entry.seq for entry in whole if entry.op.type is OpType.QUERY_ISSUED)
    entries, ports = stopped_at(issued)
    episode = resumed(entries, ports)
    drive(episode)
    written = list(episode.kernel.entries())
    # Without the search it issued, the task stopped sooner; what it did after went on from the search.
    shortened = [*written[: issued - 1], *(replace(entry, seq=entry.seq - 1) for entry in written[issued:])]

    with pytest.raises(ReplayError, match="differs"):
        replay(shortened, ports.blobs, BeliefFreeform(), WindowDetection())


def test_a_run_that_asks_its_tools_for_what_its_log_does_not_hold_says_so_before_it_stopped() -> None:
    whole, _ = stopped_at(10**6)
    entries, ports = stopped_at(len(whole) - 3)
    episode = resumed(entries, ports)
    drive(episode)
    written = list(episode.kernel.entries())
    first = next(entry for entry in written if is_policy_call(entry))
    output = ports.blobs.put(b'<search question="q1">nothing like this was searched</search>')
    changed = replace(first, op=replace(first.op, body={**first.op.body, "output_blob": output}))
    tampered = [changed if entry.seq == first.seq else entry for entry in written]

    with pytest.raises(ReplayError, match="no further search"):
        replay(tampered, ports.blobs, BeliefFreeform(), WindowDetection())

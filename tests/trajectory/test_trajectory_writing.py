"""Trajectories: the end of a task, its branches, and how records are written."""

from __future__ import annotations

import json

import pytest
from trajectory_setup import FOUNDER, QUESTION, SEARCH, run, written

from limonium.accounting import usage
from limonium.rewards import rewards
from limonium.trajectory import TrajectoryError, jsonl, trajectory

ANSWER = '<answer cites="c1">X</answer>'


def test_the_step_that_ends_the_task_is_marked() -> None:
    episode, ports, _ = run(SEARCH, f'{FOUNDER}<close question="q2"/>{ANSWER}')

    assert [record["done"] for record in written(episode, ports)] == [False, True]


def test_a_branch_is_told_apart_by_the_name_it_is_written_under() -> None:
    episode, ports, _ = run(SEARCH)
    fork = episode.fork()

    assert {record["branch"] for record in written(episode, ports)} == {""}
    assert {record["branch"] for record in written(fork, ports, "b1")} == {"b1"}


def test_rewards_and_usage_of_another_log_are_not_written_out() -> None:
    episode, ports, _ = run(SEARCH, FOUNDER)
    entries = episode.kernel.entries()
    earned = rewards(entries, ports.blobs)
    spent = usage(entries, ports.blobs)

    with pytest.raises(TrajectoryError, match="step 2 has no reward or no cost"):
        trajectory(entries, ports.blobs, earned[:1], spent)

    with pytest.raises(TrajectoryError, match="step 2 has no reward or no cost"):
        trajectory(entries, ports.blobs, earned, usage(entries[:6], ports.blobs))


def test_records_are_written_one_to_a_line_in_one_way() -> None:
    episode, ports, _ = run(SEARCH, FOUNDER)
    records = written(episode, ports)
    lines = jsonl(records).split(b"\n")

    assert lines[-1] == b""
    assert [json.loads(line) for line in lines[:-1]] == records
    assert QUESTION.encode() in lines[0]
    assert lines[0].startswith(b'{"branch":"","context":')

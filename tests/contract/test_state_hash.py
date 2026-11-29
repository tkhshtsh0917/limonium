"""The state: its hash depends on what was recorded, not on when or how long it took."""

from __future__ import annotations

from stories import story

from limonium.contract import Entry, Op, fold, state_hash


def test_equal_logs_have_equal_state_hashes() -> None:
    assert state_hash(story().state) == state_hash(story().state)


def test_the_state_does_not_depend_on_when_the_ops_were_recorded() -> None:
    log = story()
    later = [Entry(seq=entry.seq, at=entry.at + 86_400_000, op=entry.op) for entry in log.entries]

    assert state_hash(fold(later)) == state_hash(log.state)


def test_the_state_does_not_depend_on_measured_durations() -> None:
    log = story()

    def slower(entry: Entry) -> Entry:
        if "wall_ms" not in entry.op.body:
            return entry

        body = {**entry.op.body, "wall_ms": 99_999}
        op = Op(type=entry.op.type, task=entry.op.task, step=entry.op.step, actor=entry.op.actor, body=body)

        return Entry(seq=entry.seq, at=entry.at, op=op)

    assert state_hash(fold([slower(entry) for entry in log.entries])) == state_hash(log.state)

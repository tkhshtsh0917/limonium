"""The kernel: the log establishes the state, a task is resumed from it, and a sealed one is closed."""

from __future__ import annotations

import pytest
from kernel_setup import POLICY, QUOTE, fetched, note_claim, open_task

from limonium import Kernel
from limonium.contract import (
    LogInvariantError,
    OpType,
    Polarity,
    QuoteLimits,
    Violation,
    entry_line,
    fold,
    parse_entry_line,
    state_hash,
)


def test_the_log_a_kernel_writes_establishes_the_state_it_holds() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched())
    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)
    kernel.anchor(claim, "no such passage at all", Polarity.REFUTE)
    kernel.checkpoint()
    lines = [entry_line(entry) for entry in kernel.entries()]

    assert state_hash(fold(parse_entry_line(line) for line in lines)) == state_hash(kernel.state)


def test_a_task_is_resumed_from_its_log_and_its_blobs() -> None:
    kernel, ports, _ = open_task(quote_limits=QuoteLimits(min_characters=5, max_characters=400))
    claim = note_claim(kernel)
    kernel.record_source(fetched())
    kernel.next_step()
    kernel.record(OpType.STOP_REQUESTED, POLICY, {})

    resumed = Kernel.resume(ports)
    resumed.anchor(claim, "in 1999", Polarity.SUPPORT)

    assert resumed.step == 1
    assert resumed.entries()[-1].op.type is OpType.LINK_ANCHORED
    assert state_hash(resumed.state) == state_hash(fold(resumed.entries()))


def test_nothing_is_recorded_after_the_task_is_sealed() -> None:
    kernel, _, _ = open_task()

    kernel.seal()

    with pytest.raises(LogInvariantError) as error:
        kernel.record(OpType.STOP_REQUESTED, POLICY, {})

    assert error.value.code is Violation.TASK_SEALED

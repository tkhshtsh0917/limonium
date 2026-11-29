"""The kernel: a fork continues on its own."""

from __future__ import annotations

from kernel_setup import POLICY, QUOTE, fetched, note_claim, open_task, status, types

from limonium.contract import ClaimStatus, OpType, Polarity, fold, state_hash


def test_a_fork_and_its_origin_do_not_see_what_the_other_records() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)
    kernel.record_source(fetched())
    fork = kernel.fork()
    at_the_fork = state_hash(kernel.state)

    fork.anchor(claim, QUOTE, Polarity.SUPPORT)
    kernel.record(OpType.CLAIM_RETRACTED, POLICY, {"claim_id": claim, "reason_text": "Withdrawn."})

    assert status(fork, claim) is ClaimStatus.SUPPORTED
    assert status(kernel, claim) is ClaimStatus.RETRACTED
    assert types(fork)[-1] is OpType.LINK_ANCHORED
    assert types(kernel)[-1] is OpType.CLAIM_RETRACTED
    assert state_hash(fold(kernel.entries()[:4])) == at_the_fork


def test_a_fork_continues_the_log_from_where_it_was_taken() -> None:
    kernel, _, _ = open_task()
    kernel.next_step()
    note_claim(kernel)
    fork = kernel.fork()

    fork.record(OpType.STOP_REQUESTED, POLICY, {})

    assert fork.entries()[:2] == kernel.entries()
    assert all(mine is theirs for mine, theirs in zip(fork.entries(), kernel.entries(), strict=False))
    assert (fork.entries()[-1].seq, fork.entries()[-1].op.step) == (3, 1)


def test_a_fork_taken_at_the_start_of_a_step_records_under_that_step() -> None:
    kernel, _, _ = open_task()
    kernel.next_step()
    fork = kernel.fork()

    fork.record(OpType.STOP_REQUESTED, POLICY, {})

    assert fork.entries()[-1].op.step == 1

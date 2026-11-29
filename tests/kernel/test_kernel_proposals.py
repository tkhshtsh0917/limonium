"""The kernel: what an actor proposes is recorded, or recorded as rejected."""

from __future__ import annotations

from helpers import fields
from kernel_setup import CLAIM, POLICY, TASK, open_task, types

from limonium.contract import OpType, text_claim_id


def test_a_proposal_that_breaks_an_invariant_is_recorded_as_rejected() -> None:
    kernel, _, _ = open_task()
    body = {"claim_id": text_claim_id(TASK, CLAIM), "reason_text": "Withdrawn."}

    kernel.propose(OpType.CLAIM_RETRACTED, POLICY, body)
    rejected = kernel.entries()[-1].op

    assert rejected.type is OpType.PROPOSAL_REJECTED
    assert (rejected.body["kind"], rejected.body["reason_code"]) == ("CLAIM_RETRACTED", "unknown_claim")
    assert fields(rejected)["detail"] == {"actor": POLICY, "body": body}


def test_a_malformed_proposal_is_recorded_as_rejected() -> None:
    kernel, _, _ = open_task()

    kernel.propose(OpType.CLAIM_NOTED, POLICY, {"claim_id": text_claim_id(TASK, CLAIM), "text": ""})
    rejected = kernel.entries()[-1].op

    assert (rejected.body["kind"], rejected.body["reason_code"]) == ("CLAIM_NOTED", "invalid_op")


def test_a_proposal_that_is_fine_is_simply_recorded() -> None:
    kernel, _, _ = open_task()

    kernel.propose(OpType.CLAIM_NOTED, POLICY, {"claim_id": text_claim_id(TASK, CLAIM), "text": CLAIM})

    assert types(kernel) == [OpType.TASK_OPENED, OpType.CLAIM_NOTED]

"""The state: the story it comes from, and the document it is written as."""

from __future__ import annotations

import json

from logs import Log
from stories import story

from limonium.contract import CONTRACT_VERSION, ClaimStatus, OpType, canonical_bytes, claim_standings, state_document


def test_the_story_uses_every_op_type() -> None:
    assert {entry.op.type for entry in story().entries} == set(OpType)


def test_the_story_ends_with_the_statuses_its_evidence_implies() -> None:
    log = story()
    statuses = sorted(standing.status for standing in claim_standings(log.state).values())

    assert statuses == sorted(
        [ClaimStatus.SUPPORTED, ClaimStatus.SUPPORTED, ClaimStatus.STALE, ClaimStatus.RETRACTED],
    )
    assert log.state.answer is not None
    assert log.state.sealed


def test_a_state_document_is_a_canonical_value_that_carries_the_contract_version() -> None:
    document = json.loads(canonical_bytes(state_document(story().state)))

    assert document["v"] == CONTRACT_VERSION
    assert document["seq"] == len(story().entries)


def test_a_field_without_a_value_is_left_out_of_the_document() -> None:
    log = Log()
    question = log.question("Who founded the company?")

    document = json.loads(canonical_bytes(state_document(log.state)))

    assert "closure" not in document["questions"][question]
    assert "answer" not in document

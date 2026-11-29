"""The state document: one value per state, independent of clocks, and a copy that advances alone."""

from __future__ import annotations

import json

from logs import Log
from op_examples import POLICY
from stories import story

from limonium.contract import (
    CONTRACT_VERSION,
    ClaimStatus,
    Entry,
    Op,
    OpType,
    advance,
    canonical_bytes,
    claim_standings,
    fold,
    state_document,
    state_hash,
)

URL = "https://example.org/a"
OTHER_URL = "https://other.example/b"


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


def test_a_copy_advances_without_changing_the_original() -> None:
    log = Log()
    claim = log.claim("The company was founded by X.")
    before = state_hash(log.state)
    copy = log.state.copy()

    advance(copy, log.entry(OpType.CLAIM_RETRACTED, POLICY, {"claim_id": claim, "reason_text": "Withdrawn."}))

    assert state_hash(log.state) == before
    assert state_hash(copy) != before


def test_the_original_advances_without_changing_a_copy() -> None:
    log = Log()
    claim = log.claim("The company was founded by X.")
    other = log.claim("X started the company.")
    copy = log.state.copy()
    before = state_hash(copy)

    log.anchor(claim, log.document(URL, "page"))
    log.equate(claim, other)
    log.resolve([claim], kept=[claim])
    log.request_stop()

    assert state_hash(copy) == before

"""The state document: one value per state, independent of clocks, and a copy that advances alone."""

from __future__ import annotations

import json

from logs import Log
from op_examples import EXAMPLES, POLICY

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


def story() -> Log:
    """A task that uses every op type the vocabulary has."""
    log = Log(required_tier=1)
    question = log.question("Who founded the company?")
    part = log.question("When was the company founded?", parent=question)

    log.next_step()
    log.record(OpType.MODEL_CALLED, "kernel", dict(EXAMPLES[OpType.MODEL_CALLED][1]))
    log.record(OpType.VIEW_RENDERED, "kernel", dict(EXAMPLES[OpType.VIEW_RENDERED][1]))
    query = log.issue("company founder", for_question=question)
    text = log.document(URL, "page", site="example.org")
    other_text = log.document(OTHER_URL, "other page", site="other.example")
    log.results(query, URL, OTHER_URL)

    log.next_step()
    founder = log.claim("The company was founded by X.", for_question=question)
    rival = log.claim("The company was founded by Y.", for_question=question)
    same = log.claim("X started the company.", key={"entity": "company", "attribute": "founder"})
    support = log.anchor(founder, text, "support")
    refutation = log.anchor(founder, other_text, "refute")
    log.anchor(rival, other_text, "support")
    log.record(OpType.PROPOSAL_REJECTED, "kernel", dict(EXAMPLES[OpType.PROPOSAL_REJECTED][1]))
    log.judge(founder, support, "entails", tier=2)
    log.judge(founder, refutation, "contradicts", tier=1)
    log.equate(founder, same)
    log.distinguish(founder, rival, tier=2)
    log.equate(rival, same)
    log.revoke(rival, same)
    log.resolve([founder, rival], kept=[founder])

    log.next_step()
    dead = log.issue("company founder Y", for_question=part)
    log.results(dead)
    log.dead_end(dead)
    hypothesis = log.hypothesis("The founder may have left in 2005.")
    log.lead(hypothesis)
    withdrawn = log.claim("The company has 40 employees.")
    log.retract(withdrawn)
    log.fetch(OTHER_URL, "corrected page", site="other.example")
    log.invalidate(OTHER_URL, "other page", "corrected page")
    log.close(part, "abandoned")
    log.close(question, by_claims=[founder])

    log.next_step()
    log.request_stop()
    log.veto()
    log.request_stop()
    log.checkpoint()
    log.answer(founder)
    log.seal()

    return log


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

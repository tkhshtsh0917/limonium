"""The state: a copy and its original advance apart."""

from __future__ import annotations

from logs import Log
from op_examples import POLICY

from limonium.contract import OpType, advance, state_hash

URL = "https://example.org/a"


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

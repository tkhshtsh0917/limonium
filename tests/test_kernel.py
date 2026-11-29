"""The kernel: it alone writes the log, and the log it writes establishes the state it holds."""

from __future__ import annotations

import json
from typing import Any

import pytest

from limonium import Fetched, Kernel, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import (
    ClaimStatus,
    Criteria,
    LogInvariantError,
    Op,
    OpType,
    OpValidationError,
    Polarity,
    QuoteLimits,
    Violation,
    blob_id,
    canonical_bytes,
    claim_standings,
    entry_line,
    fold,
    parse_entry_line,
    state_hash,
    text_claim_id,
)

TASK = "task-1"
POLICY = "policy:model@1"
START = 1_764_403_200_000
URL = "https://example.org/a"
OTHER_URL = "https://other.example/b"
PAGE = b"The company was founded by X in 1999. It moved to Osaka in 2005."
REWRITTEN = b"The company was founded by Y in 2001."
CLAIM = "The company was founded by X."
QUOTE = "founded by X in 1999"


def open_task(*, quote_limits: QuoteLimits | None = None) -> tuple[Kernel, Ports, ManualClock]:
    clock = ManualClock(START)
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=clock)
    spec = TaskSpec(
        task=TASK,
        question_text="Who founded the company?",
        criteria=Criteria(required_tier=0, min_sources=1),
        quote_limits=quote_limits or QuoteLimits(),
        settings={"note": "test"},
    )

    return Kernel.open(spec, ports), ports, clock


def fetched(url: str = URL, content: bytes = PAGE, *, http_status: int = 200, site: str = "example.org") -> Fetched:
    return Fetched(tool="fetch@1", url=url, site=site, content=content, http_status=http_status)


def note_claim(kernel: Kernel, text: str = CLAIM) -> str:
    claim = text_claim_id(TASK, text)

    kernel.record(OpType.CLAIM_NOTED, POLICY, {"claim_id": claim, "text": text})

    return claim


def fields(op: Op) -> dict[str, Any]:
    """The body of ``op`` as plain data, for comparing with what a test expects."""
    fields: dict[str, Any] = json.loads(canonical_bytes(op.body))

    return fields


def types(kernel: Kernel) -> list[OpType]:
    return [entry.op.type for entry in kernel.entries()]


def status(kernel: Kernel, claim: str) -> ClaimStatus:
    return claim_standings(kernel.state)[claim].status


def test_opening_a_task_records_it_as_the_first_entry() -> None:
    kernel, ports, _ = open_task()
    (opened,) = kernel.entries()
    config = json.loads(ports.blobs.get(fields(opened.op)["config_hash"]))

    assert (opened.seq, opened.at, opened.op.type) == (1, START, OpType.TASK_OPENED)
    assert config == {"quote_limits": {"min_characters": 12, "max_characters": 400}, "settings": {"note": "test"}}
    assert fields(opened.op)["versions"]["extractor"] == "plain@1"


def test_ops_take_the_next_position_and_the_time_of_the_clock() -> None:
    kernel, _, clock = open_task()

    clock.advance(40)
    note_claim(kernel)
    clock.advance(2)
    kernel.record(OpType.STOP_REQUESTED, POLICY, {})

    assert [(entry.seq, entry.at) for entry in kernel.entries()] == [(1, START), (2, START + 40), (3, START + 42)]


def test_ops_are_recorded_under_the_step_in_progress() -> None:
    kernel, _, _ = open_task()

    note_claim(kernel)
    kernel.next_step()
    kernel.record(OpType.STOP_REQUESTED, POLICY, {})

    assert [entry.op.step for entry in kernel.entries()] == [0, 0, 1]
    assert kernel.step == 1


def test_a_fact_the_task_already_holds_is_not_recorded_again() -> None:
    kernel, _, _ = open_task()

    note_claim(kernel)
    note_claim(kernel)

    assert types(kernel) == [OpType.TASK_OPENED, OpType.CLAIM_NOTED]


def test_an_op_that_breaks_an_invariant_is_refused_and_leaves_no_trace() -> None:
    kernel, _, _ = open_task()
    before = state_hash(kernel.state)

    with pytest.raises(LogInvariantError) as error:
        kernel.record(OpType.CLAIM_RETRACTED, POLICY, {"claim_id": text_claim_id(TASK, CLAIM), "reason_text": "x"})

    assert error.value.code is Violation.UNKNOWN_CLAIM
    assert len(kernel.entries()) == 1
    assert state_hash(kernel.state) == before


def test_a_malformed_op_of_the_kernel_itself_is_an_error() -> None:
    kernel, _, _ = open_task()

    with pytest.raises(OpValidationError):
        kernel.record(OpType.CLAIM_NOTED, POLICY, {"claim_id": text_claim_id(TASK, CLAIM), "text": ""})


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


def test_a_fetched_source_is_stored_with_its_text() -> None:
    kernel, ports, _ = open_task()

    text_blob = kernel.record_source(fetched())
    fetch = kernel.entries()[1].op

    assert types(kernel)[1:] == [OpType.SOURCE_FETCHED, OpType.TEXT_EXTRACTED]
    assert (fetch.actor, fetch.body["raw_blob"], fetch.body["fetched_at"]) == ("tool:fetch@1", blob_id(PAGE), START)
    assert ports.blobs.get(text_blob) == PAGE


def test_fetching_the_same_content_again_records_the_fetch_and_nothing_else() -> None:
    kernel, _, _ = open_task()

    kernel.record_source(fetched())
    kernel.record_source(fetched())

    assert types(kernel)[1:] == [OpType.SOURCE_FETCHED, OpType.TEXT_EXTRACTED, OpType.SOURCE_FETCHED]


def test_new_content_at_a_url_invalidates_what_it_served_before() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched())
    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)
    kernel.record_source(fetched(content=REWRITTEN))

    assert OpType.SOURCE_INVALIDATED in types(kernel)
    assert status(kernel, claim) is ClaimStatus.STALE


def test_a_failed_fetch_invalidates_nothing() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched())
    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)
    kernel.record_source(fetched(content=b"Service unavailable", http_status=503))

    assert OpType.SOURCE_INVALIDATED not in types(kernel)
    assert status(kernel, claim) is ClaimStatus.SUPPORTED


def test_content_that_a_url_serves_again_counts_again() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched())
    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)
    kernel.record_source(fetched(content=REWRITTEN))
    kernel.record_source(fetched())

    assert status(kernel, claim) is ClaimStatus.SUPPORTED


def test_a_quote_is_anchored_to_the_bytes_it_occupies() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)
    text_blob = kernel.record_source(fetched())

    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)
    link = kernel.entries()[-1].op
    start = PAGE.index(QUOTE.encode())

    assert link.type is OpType.LINK_ANCHORED
    assert fields(link)["span"] == {"text_blob": text_blob, "start": start, "end": start + len(QUOTE)}
    assert status(kernel, claim) is ClaimStatus.SUPPORTED


def test_a_quote_found_in_two_texts_is_anchored_in_the_one_fetched_last() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched(URL, PAGE))
    latest = kernel.record_source(fetched(OTHER_URL, b"Records agree: " + PAGE, site="other.example"))
    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)
    link = kernel.entries()[-1].op

    assert (fields(link)["span"]["text_blob"], fields(link)["n_candidates"]) == (latest, 2)


def test_a_quote_that_occurs_nowhere_is_recorded_as_rejected() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched())
    kernel.anchor(claim, "founded by Y in 2001", Polarity.SUPPORT)
    rejected = kernel.entries()[-1].op

    assert (rejected.body["kind"], rejected.body["reason_code"]) == ("quote", "quote_not_found")
    assert fields(rejected)["detail"] == {"claim_id": claim, "polarity": "support", "quote": "founded by Y in 2001"}
    assert status(kernel, claim) is ClaimStatus.NOTED


def test_a_quote_is_not_searched_in_content_that_was_replaced() -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched())
    kernel.record_source(fetched(content=REWRITTEN))
    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)

    assert kernel.entries()[-1].op.body["reason_code"] == "quote_not_found"


def test_the_limits_of_the_task_decide_which_quotes_are_too_short() -> None:
    strict, _, _ = open_task()
    lenient, _, _ = open_task(quote_limits=QuoteLimits(min_characters=5, max_characters=400))

    for kernel in (strict, lenient):
        kernel.record_source(fetched())
        kernel.anchor(note_claim(kernel), "in 1999", Polarity.SUPPORT)

    assert strict.entries()[-1].op.body["reason_code"] == "quote_too_short"
    assert lenient.entries()[-1].op.type is OpType.LINK_ANCHORED


def test_a_quote_for_a_claim_that_was_never_noted_is_recorded_as_rejected() -> None:
    kernel, _, _ = open_task()

    kernel.record_source(fetched())
    kernel.anchor(text_claim_id(TASK, CLAIM), QUOTE, Polarity.SUPPORT)
    rejected = kernel.entries()[-1].op

    assert (rejected.body["kind"], rejected.body["reason_code"]) == ("LINK_ANCHORED", "unknown_claim")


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

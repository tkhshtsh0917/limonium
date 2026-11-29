"""Logs that break exactly one invariant, each named after what its last entry does."""

from __future__ import annotations

from collections.abc import Callable

from logs import AT, Log
from op_examples import KERNEL, POLICY, TASK, digest, example_op

from limonium.contract import Entry, LogInvariantError, Op, OpType, Violation

URL = "https://example.org/a"
OTHER_URL = "https://other.example/b"
CLAIM = "The company was founded by X."
QUESTION = "Who founded the company?"


def supported_claim(log: Log) -> str:
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))

    return claim


def empty_log() -> list[Entry]:
    return []


def log_that_starts_with_another_op() -> list[Entry]:
    return [Entry(seq=1, at=AT, op=example_op(OpType.STOP_REQUESTED, step=0))]


def log_that_starts_at_a_later_position() -> list[Entry]:
    return [Entry(seq=2, at=AT, op=Log().entries[0].op)]


def task_opened_again(log: Log) -> None:
    log.record(OpType.TASK_OPENED, KERNEL, dict(log.entries[0].op.body))


def position_skipped(log: Log) -> None:
    op = Op(type=OpType.STOP_REQUESTED, task=TASK, step=0, actor=POLICY, body={})

    log.attempt(Entry(seq=log.state.seq + 2, at=AT, op=op))


def op_of_another_task(log: Log) -> None:
    op = Op(type=OpType.STOP_REQUESTED, task="task-2", step=0, actor=POLICY, body={})

    log.attempt(Entry(seq=log.state.seq + 1, at=AT, op=op))


def step_before_the_current_one(log: Log) -> None:
    log.next_step()
    log.request_stop()
    log.step = 0
    log.request_stop()


def op_after_the_seal(log: Log) -> None:
    log.seal()
    log.request_stop()


def claim_noted_twice(log: Log) -> None:
    log.claim(CLAIM)
    log.claim(CLAIM)


def claim_noted_again_with_other_spacing(log: Log) -> None:
    log.claim(CLAIM)
    log.claim(f"  {CLAIM.upper()}  ")


def source_that_changes_its_site(log: Log) -> None:
    log.fetch(URL, "page", site="example.org")
    log.fetch(URL, "page", site="other.example")


def text_of_a_blob_never_fetched(log: Log) -> None:
    log.extract(digest("a"))


def invalidation_of_a_url_never_fetched(log: Log) -> None:
    log.invalidate(URL, "page", "rewritten page")


def invalidation_by_content_never_fetched(log: Log) -> None:
    log.fetch(URL, "page")
    log.invalidate(URL, "page", "rewritten page")


def invalidation_by_content_of_another_url(log: Log) -> None:
    log.fetch(URL, "page")
    log.fetch(OTHER_URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")


def invalidation_of_content_already_replaced(log: Log) -> None:
    log.fetch(URL, "page")
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")
    log.invalidate(URL, "page", "rewritten page")


def question_under_an_unknown_parent(log: Log) -> None:
    log.question(QUESTION, parent=digest("9"))


def closing_an_unknown_question(log: Log) -> None:
    log.close(digest("9"), "abandoned")


def closing_a_question_by_an_unknown_claim(log: Log) -> None:
    log.close(log.question(QUESTION), by_claims=[digest("9")])


def closing_a_question_by_a_claim_that_is_not_citable(log: Log) -> None:
    log.close(log.question(QUESTION), by_claims=[log.claim(CLAIM)])


def closing_an_abandoned_question(log: Log) -> None:
    question = log.question(QUESTION)

    log.close(question, "abandoned")
    log.close(question, "abandoned")


def closing_an_answered_question(log: Log) -> None:
    question = log.question(QUESTION)
    claim = supported_claim(log)

    log.close(question, by_claims=[claim])
    log.close(question, by_claims=[claim])


def query_for_an_unknown_question(log: Log) -> None:
    log.issue("company founder", for_question=digest("9"))


def results_of_a_query_never_issued(log: Log) -> None:
    log.results(digest("9"), URL)


def results_returned_twice_for_one_issue(log: Log) -> None:
    query = log.issue("company founder")

    log.results(query, URL)
    log.results(query, URL)


def result_with_a_blob_fetched_elsewhere(log: Log) -> None:
    query = log.issue("company founder")
    raw_blob = log.fetch(OTHER_URL, "page")
    body = {"query_id": query, "results": [{"url": URL, "raw_blob": raw_blob}], "wall_ms": 1}

    log.record(OpType.QUERY_RETURNED, KERNEL, body)  # type: ignore[arg-type]


def dead_end_of_an_unknown_target(log: Log) -> None:
    log.dead_end(digest("9"))


def claim_for_an_unknown_question(log: Log) -> None:
    log.claim(CLAIM, for_question=digest("9"))


def quote_for_an_unknown_claim(log: Log) -> None:
    log.anchor(digest("9"), log.document(URL, "page"))


def quote_for_a_retracted_claim(log: Log) -> None:
    claim = log.claim(CLAIM)

    log.retract(claim)
    log.anchor(claim, log.document(URL, "page"))


def quote_from_a_text_never_extracted(log: Log) -> None:
    log.anchor(log.claim(CLAIM), digest("b"))


def retraction_of_an_unknown_claim(log: Log) -> None:
    log.retract(digest("9"))


def verdict_on_an_unknown_claim(log: Log) -> None:
    log.judge(digest("9"), digest("8"), "entails")


def verdict_on_a_quote_never_anchored(log: Log) -> None:
    log.judge(supported_claim(log), digest("8"), "entails")


def sameness_with_an_unknown_claim(log: Log) -> None:
    log.equate(log.claim(CLAIM), digest("9"))


def difference_from_an_unknown_claim(log: Log) -> None:
    log.distinguish(log.claim(CLAIM), digest("9"))


def revocation_without_a_finding_of_sameness(log: Log) -> None:
    log.revoke(log.claim(CLAIM), log.claim("Another claim."))


def revocation_of_a_finding_already_revoked(log: Log) -> None:
    one, other = log.claim(CLAIM), log.claim("Another claim.")

    log.equate(one, other)
    log.revoke(one, other)
    log.revoke(one, other)


def ruling_on_an_unknown_claim(log: Log) -> None:
    log.resolve([digest("9")], kept=[])


def veto_without_a_stop_request(log: Log) -> None:
    log.veto()


def veto_of_a_request_already_vetoed(log: Log) -> None:
    log.request_stop()
    log.veto()
    log.veto()


def answer_that_cites_a_claim_that_is_not_citable(log: Log) -> None:
    log.answer(log.claim(CLAIM))


def answer_that_cites_an_unknown_claim(log: Log) -> None:
    log.answer(digest("9"))


def second_answer(log: Log) -> None:
    log.answer()
    log.answer()


def checkpoint_of_another_state(log: Log) -> None:
    log.record(OpType.CHECKPOINTED, KERNEL, {"state_hash": digest("3")})


def lead_for_an_unknown_hypothesis(log: Log) -> None:
    log.lead(digest("9"))


def lead_for_a_hypothesis_of_the_model(log: Log) -> None:
    log.lead(log.hypothesis("The founder may be X.", "parametric"))


def lead_from_the_task_itself(log: Log) -> None:
    log.lead(log.hypothesis("The founder may be X."), from_task=TASK)


def _with_the_rejected_entry(build: Callable[[Log], None]) -> Callable[[], list[Entry]]:
    def entries() -> list[Entry]:
        log = Log()

        try:
            build(log)
        except LogInvariantError:
            assert log.rejected is not None
            return [*log.entries, log.rejected]

        raise AssertionError(f"{build.__name__} recorded a valid log")

    return entries


_WHOLE_LOGS: list[tuple[Callable[[], list[Entry]], Violation]] = [
    (empty_log, Violation.EMPTY_LOG),
    (log_that_starts_with_another_op, Violation.NOT_OPENED_FIRST),
    (log_that_starts_at_a_later_position, Violation.NOT_OPENED_FIRST),
]

_REJECTED_OPS: list[tuple[Callable[[Log], None], Violation]] = [
    (task_opened_again, Violation.OPENED_TWICE),
    (position_skipped, Violation.SEQ_GAP),
    (op_of_another_task, Violation.OTHER_TASK),
    (step_before_the_current_one, Violation.STEP_WENT_BACK),
    (op_after_the_seal, Violation.TASK_SEALED),
    (claim_noted_twice, Violation.DUPLICATE_FACT),
    (claim_noted_again_with_other_spacing, Violation.DUPLICATE_FACT),
    (source_that_changes_its_site, Violation.SITE_CHANGED),
    (text_of_a_blob_never_fetched, Violation.UNKNOWN_BLOB),
    (invalidation_of_a_url_never_fetched, Violation.UNKNOWN_SOURCE),
    (invalidation_by_content_never_fetched, Violation.UNKNOWN_BLOB),
    (invalidation_by_content_of_another_url, Violation.UNKNOWN_BLOB),
    (invalidation_of_content_already_replaced, Violation.SOURCE_NOT_LIVE),
    (question_under_an_unknown_parent, Violation.UNKNOWN_QUESTION),
    (closing_an_unknown_question, Violation.UNKNOWN_QUESTION),
    (closing_a_question_by_an_unknown_claim, Violation.UNKNOWN_CLAIM),
    (closing_a_question_by_a_claim_that_is_not_citable, Violation.CLAIMS_NOT_CITABLE),
    (closing_an_abandoned_question, Violation.QUESTION_SETTLED),
    (closing_an_answered_question, Violation.QUESTION_SETTLED),
    (query_for_an_unknown_question, Violation.UNKNOWN_QUESTION),
    (results_of_a_query_never_issued, Violation.NO_QUERY_PENDING),
    (results_returned_twice_for_one_issue, Violation.NO_QUERY_PENDING),
    (result_with_a_blob_fetched_elsewhere, Violation.UNKNOWN_BLOB),
    (dead_end_of_an_unknown_target, Violation.UNKNOWN_TARGET),
    (claim_for_an_unknown_question, Violation.UNKNOWN_QUESTION),
    (quote_for_an_unknown_claim, Violation.UNKNOWN_CLAIM),
    (quote_for_a_retracted_claim, Violation.CLAIM_RETRACTED),
    (quote_from_a_text_never_extracted, Violation.UNKNOWN_BLOB),
    (retraction_of_an_unknown_claim, Violation.UNKNOWN_CLAIM),
    (verdict_on_an_unknown_claim, Violation.UNKNOWN_CLAIM),
    (verdict_on_a_quote_never_anchored, Violation.UNKNOWN_LINK),
    (sameness_with_an_unknown_claim, Violation.UNKNOWN_CLAIM),
    (difference_from_an_unknown_claim, Violation.UNKNOWN_CLAIM),
    (revocation_without_a_finding_of_sameness, Violation.NOTHING_TO_REVOKE),
    (revocation_of_a_finding_already_revoked, Violation.NOTHING_TO_REVOKE),
    (ruling_on_an_unknown_claim, Violation.UNKNOWN_CLAIM),
    (veto_without_a_stop_request, Violation.NO_STOP_PENDING),
    (veto_of_a_request_already_vetoed, Violation.NO_STOP_PENDING),
    (answer_that_cites_a_claim_that_is_not_citable, Violation.CLAIMS_NOT_CITABLE),
    (answer_that_cites_an_unknown_claim, Violation.CLAIMS_NOT_CITABLE),
    (second_answer, Violation.ALREADY_ANSWERED),
    (checkpoint_of_another_state, Violation.CHECKPOINT_MISMATCH),
    (lead_for_an_unknown_hypothesis, Violation.UNKNOWN_HYPOTHESIS),
    (lead_for_a_hypothesis_of_the_model, Violation.NOT_A_LEAD),
    (lead_from_the_task_itself, Violation.OWN_TASK_LEAD),
]

# Each broken log: its name, a function that builds its entries, and the invariant it breaks.
BROKEN_LOGS: list[tuple[str, Callable[[], list[Entry]], Violation]] = [
    *((build.__name__, build, code) for build, code in _WHOLE_LOGS),
    *((build.__name__, _with_the_rejected_entry(build), code) for build, code in _REJECTED_OPS),
]

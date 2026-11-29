"""The kernel: quotes are anchored in the texts that are still served."""

from __future__ import annotations

from helpers import fields
from kernel_setup import CLAIM, PAGE, QUOTE, REWRITTEN, TASK, URL, fetched, note_claim, open_task, status

from limonium.contract import ClaimStatus, OpType, Polarity, QuoteLimits, text_claim_id

OTHER_URL = "https://other.example/b"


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

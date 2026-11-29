"""The kernel: fetched sources, and what new content at a URL invalidates."""

from __future__ import annotations

import pytest
from kernel_setup import PAGE, QUOTE, REWRITTEN, START, fetched, note_claim, open_task, status, types

from limonium.contract import ClaimStatus, OpType, Polarity, blob_id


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


@pytest.mark.parametrize("http_status", [199, 300, 503], ids=["just below success", "just above success", "an error"])
def test_a_fetch_that_did_not_succeed_invalidates_nothing(http_status: int) -> None:
    kernel, _, _ = open_task()
    claim = note_claim(kernel)

    kernel.record_source(fetched())
    kernel.anchor(claim, QUOTE, Polarity.SUPPORT)
    kernel.record_source(fetched(content=b"Service unavailable", http_status=http_status))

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

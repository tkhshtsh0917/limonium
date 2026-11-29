"""Standing: a claim goes stale when its source changes, and how it recovers."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_URL, URL, status_of
from logs import Log

from limonium.contract import ClaimStatus


def test_a_claim_goes_stale_when_its_source_changes() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")

    assert status_of(log, claim) is ClaimStatus.STALE


def test_a_stale_claim_recovers_when_a_quote_is_anchored_in_the_new_text() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    rewritten = log.document(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")
    log.anchor(claim, rewritten)

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_a_stale_claim_recovers_when_the_source_serves_the_old_content_again() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")
    log.invalidate(URL, "rewritten page", "page")

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_a_text_that_another_url_still_serves_stays_live() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.fetch(OTHER_URL, "page", site="other.example")
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_refuting_evidence_from_a_changed_source_no_longer_counts() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"), "support")
    log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")
    log.fetch(OTHER_URL, "corrected page")
    log.invalidate(OTHER_URL, "other page", "corrected page")

    assert status_of(log, claim) is ClaimStatus.SUPPORTED

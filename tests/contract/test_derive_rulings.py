"""Standing: retraction, and rulings on contested claims."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_URL, URL, status_of
from logs import Log

from limonium.contract import ClaimStatus


def test_a_retracted_claim_is_retracted_whatever_supports_it() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.retract(claim)

    assert status_of(log, claim) is ClaimStatus.RETRACTED


def contested_claim(log: Log) -> str:
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"), "support")
    log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    return claim


def test_a_ruling_that_keeps_a_claim_overrules_the_evidence_against_it() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[claim])

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_a_ruling_that_drops_a_claim_overrules_the_evidence_for_it() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[])

    assert status_of(log, claim) is ClaimStatus.REFUTED


def test_evidence_found_after_a_ruling_reopens_the_conflict() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[claim])
    log.anchor(claim, log.document("https://third.example/c", "third page"), "refute")

    assert status_of(log, claim) is ClaimStatus.CONTESTED


def test_a_verdict_given_after_a_ruling_reopens_the_conflict() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    support = log.anchor(claim, log.document(URL, "page"), "support")
    refutation = log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    log.judge(claim, support, "entails")
    log.judge(claim, refutation, "contradicts")
    log.resolve([claim], kept=[claim])
    log.judge(claim, refutation, "contradicts", tier=2)

    assert status_of(log, claim) is ClaimStatus.CONTESTED


def test_of_two_rival_claims_the_one_not_kept_is_refuted_even_without_a_quote_against_it() -> None:
    log = Log()
    kept = log.claim("The company was founded in 1999.")
    dropped = log.claim("The company was founded in 2001.")

    log.anchor(kept, log.document(URL, "page"))
    log.anchor(dropped, log.document(OTHER_URL, "other page"))
    log.resolve([kept, dropped], kept=[kept])

    assert status_of(log, kept) is ClaimStatus.SUPPORTED
    assert status_of(log, dropped) is ClaimStatus.REFUTED


def test_the_latest_ruling_on_a_claim_decides() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[])
    log.resolve([claim], kept=[claim])

    assert status_of(log, claim) is ClaimStatus.SUPPORTED

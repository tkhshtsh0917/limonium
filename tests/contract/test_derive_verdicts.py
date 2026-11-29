"""Standing: which verdict decides, and what support and refutation make of a claim together."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_URL, URL, status_of
from logs import Log

from limonium.contract import ClaimStanding, ClaimStatus, citable_claims, claim_standings


def test_a_verdict_overrides_the_proposed_polarity() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"), "support")

    log.judge(claim, span, "contradicts")

    assert status_of(log, claim) is ClaimStatus.REFUTED


def test_the_higher_tier_decides_whatever_the_order() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails", tier=2)
    log.judge(claim, span, "contradicts", tier=1)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=2)


def test_within_a_tier_the_later_verdict_decides() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails")
    log.judge(claim, span, "contradicts")

    assert status_of(log, claim) is ClaimStatus.REFUTED


def test_a_neutral_verdict_neither_supports_nor_refutes() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "neutral")

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_support_and_refutation_together_make_a_claim_contested() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"), "support")
    log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    assert status_of(log, claim) is ClaimStatus.CONTESTED
    assert citable_claims(log.state) == frozenset()


def test_a_refutation_that_awaits_judgment_keeps_a_supported_claim_from_being_cited() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    support = log.anchor(claim, log.document(URL, "page"), "support")
    refutation = log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    log.judge(claim, support, "entails")
    waiting = status_of(log, claim)
    log.judge(claim, refutation, "neutral")

    assert waiting is ClaimStatus.ANCHORED
    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_support_that_awaits_judgment_keeps_a_claim_from_being_refuted() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    refutation = log.anchor(claim, log.document(URL, "page"), "refute")

    log.anchor(claim, log.document(OTHER_URL, "other page"), "support")
    log.judge(claim, refutation, "contradicts")

    assert status_of(log, claim) is ClaimStatus.ANCHORED

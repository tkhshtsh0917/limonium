"""Standing: sameness and difference at different tiers, and what equals share."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_CLAIM, OTHER_URL, URL, status_of
from logs import Log

from limonium.contract import ClaimStatus


def test_a_finding_of_difference_at_a_higher_tier_overrides_sameness() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.distinguish(supported, bare, tier=2)
    log.equate(supported, bare, tier=1)

    assert status_of(log, bare) is ClaimStatus.NOTED


def test_sameness_found_below_the_required_tier_shares_nothing() -> None:
    log = Log(required_tier=2)
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)
    span = log.anchor(supported, log.document(URL, "page"))

    log.judge(supported, span, "entails", tier=2)
    log.equate(supported, bare, tier=1)

    assert status_of(log, supported) is ClaimStatus.SUPPORTED
    assert status_of(log, bare) is ClaimStatus.NOTED


def test_evidence_against_one_claim_counts_against_its_equals() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    refuted = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"), "support")
    log.anchor(refuted, log.document(OTHER_URL, "other page"), "refute")
    log.equate(supported, refuted)

    assert status_of(log, supported) is ClaimStatus.CONTESTED
    assert status_of(log, refuted) is ClaimStatus.CONTESTED


def test_a_retracted_claim_shares_no_evidence() -> None:
    log = Log()
    retracted = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(retracted, log.document(URL, "page"))
    log.equate(retracted, bare)
    log.retract(retracted)

    assert status_of(log, bare) is ClaimStatus.NOTED

"""Standing: the status of a claim follows from its quotes, the verdicts on them and the criteria."""

from __future__ import annotations

from derive_setup import CLAIM, URL, status_of
from logs import Log

from limonium.contract import ClaimStanding, ClaimStatus, citable_claims, claim_standings


def test_a_claim_without_a_quote_is_only_noted() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.NOTED)


def test_an_anchored_quote_supports_its_claim_when_no_judge_is_required() -> None:
    log = Log(required_tier=0)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=0)


def test_an_anchored_quote_awaits_judgment_when_a_judge_is_required() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))

    assert status_of(log, claim) is ClaimStatus.ANCHORED
    assert claim not in citable_claims(log.state)


def test_a_verdict_at_the_required_tier_makes_a_claim_citable() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails", tier=1)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=1)
    assert citable_claims(log.state) == {claim}


def test_a_verdict_below_the_required_tier_leaves_a_claim_waiting() -> None:
    log = Log(required_tier=2)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails", tier=1)

    assert status_of(log, claim) is ClaimStatus.ANCHORED

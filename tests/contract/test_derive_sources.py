"""Standing: what counts as one source, and the tier that enough sources reach."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_URL, URL, status_of
from logs import Log

from limonium.contract import ClaimStanding, ClaimStatus, claim_standings


def test_two_quotes_from_one_site_are_one_source() -> None:
    log = Log(min_sources=2)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page", site="example.org"))
    log.anchor(claim, log.document("https://example.org/b", "other page", site="example.org"))

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_quotes_from_two_sites_are_two_sources() -> None:
    log = Log(min_sources=2)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page", site="example.org"))
    log.anchor(claim, log.document(OTHER_URL, "other page", site="other.example"))

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_one_text_served_by_two_sites_is_one_source() -> None:
    log = Log(min_sources=2)
    claim = log.claim(CLAIM)
    text = log.document(URL, "page", site="example.org")

    log.fetch(OTHER_URL, "page", site="other.example")
    log.anchor(claim, text)
    log.anchor(claim, text)

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_the_tier_of_support_is_the_highest_that_enough_sources_reach() -> None:
    log = Log(required_tier=1, min_sources=2)
    claim = log.claim(CLAIM)
    strong = log.anchor(claim, log.document(URL, "page", site="example.org"))
    weak = log.anchor(claim, log.document(OTHER_URL, "other page", site="other.example"))

    log.judge(claim, strong, "entails", tier=2)
    log.judge(claim, weak, "entails", tier=1)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=1)

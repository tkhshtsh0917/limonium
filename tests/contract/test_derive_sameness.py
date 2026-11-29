"""Standing: claims found to be the same share their evidence."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_CLAIM, URL, status_of
from logs import Log

from limonium.contract import ClaimStatus

THIRD_CLAIM = "X is the founder."


def test_claims_found_to_be_the_same_share_their_evidence() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, bare)

    assert status_of(log, bare) is ClaimStatus.SUPPORTED


def test_sameness_carries_over_a_chain_of_claims() -> None:
    log = Log()
    supported, middle, bare = log.claim(CLAIM), log.claim(OTHER_CLAIM), log.claim(THIRD_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, middle)
    log.equate(middle, bare)

    assert status_of(log, bare) is ClaimStatus.SUPPORTED


def test_a_group_with_a_pair_found_to_differ_shares_nothing() -> None:
    log = Log()
    supported, middle, bare = log.claim(CLAIM), log.claim(OTHER_CLAIM), log.claim(THIRD_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, middle)
    log.equate(middle, bare)
    log.distinguish(supported, bare)

    assert status_of(log, middle) is ClaimStatus.NOTED
    assert status_of(log, bare) is ClaimStatus.NOTED
    assert status_of(log, supported) is ClaimStatus.SUPPORTED


def test_a_revoked_finding_of_sameness_shares_nothing() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, bare)
    log.revoke(supported, bare)

    assert status_of(log, bare) is ClaimStatus.NOTED


def test_sameness_found_again_after_a_revocation_counts() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, bare, tier=1)
    log.revoke(supported, bare)
    log.equate(supported, bare, tier=2)

    assert status_of(log, bare) is ClaimStatus.SUPPORTED

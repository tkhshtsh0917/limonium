"""URLs, claims and the status of a claim: shared by the tests of what is derived from a state."""

from __future__ import annotations

from logs import Log

from limonium.contract import ClaimStatus, claim_standings

URL = "https://example.org/a"
OTHER_URL = "https://other.example/b"
CLAIM = "The company was founded by X."
OTHER_CLAIM = "X started the company."


def status_of(log: Log, claim: str) -> ClaimStatus:
    return claim_standings(log.state)[claim].status

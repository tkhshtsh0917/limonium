"""The standing of claims: what their live evidence amounts to under the criteria of the task."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ..criteria import ANCHOR_TIER, JUDGE_TIERS, Criteria
from ..state import State
from ..vocabulary import Verdict
from .live import Evidence, live_evidence
from .pools import claim_pools
from .standing import ClaimStanding, ClaimStatus


@dataclass(frozen=True, slots=True)
class _Ruling:
    """The latest resolution that names a claim, and whether the claim was kept."""

    seq: int
    kept: bool


_TIERS_FROM_THE_TOP = sorted((ANCHOR_TIER, *JUDGE_TIERS), reverse=True)


def claim_standings(state: State) -> dict[str, ClaimStanding]:
    """Return the standing of every claim of ``state`` under the task's criteria."""
    criteria = state.opening.criteria
    evidence = {claim_id: live_evidence(state, claim) for claim_id, claim in state.claims.items()}
    pools = claim_pools(state)
    standings = {}

    for claim_id, claim in state.claims.items():
        pool = pools[claim_id]
        pooled = [item for member in pool for item in evidence[member]]
        has_links = any(state.claims[member].links for member in pool)

        if claim.retracted_at is not None:
            standings[claim_id] = ClaimStanding(ClaimStatus.RETRACTED)
        elif has_links and not pooled:
            standings[claim_id] = ClaimStanding(ClaimStatus.STALE)
        else:
            standings[claim_id] = _standing_of_evidence(pooled, _latest_ruling(state, claim_id), criteria)

    return standings


def citable_claims(state: State) -> frozenset[str]:
    """Return the claims an answer may cite: those that are supported."""
    standings = claim_standings(state)

    return frozenset(claim_id for claim_id in standings if standings[claim_id].status is ClaimStatus.SUPPORTED)


def _standing_of_evidence(evidence: Sequence[Evidence], ruling: _Ruling | None, criteria: Criteria) -> ClaimStanding:
    standing = _after_ruling(evidence, ruling)
    decided = [item for item in standing if item.tier >= criteria.required_tier]
    pending = [item for item in standing if item.tier < criteria.required_tier]
    support = [item for item in decided if item.verdict == Verdict.ENTAILS]
    against = [item for item in decided if item.verdict == Verdict.CONTRADICTS]
    rejected = ruling is not None and not ruling.kept

    if support and against:
        return ClaimStanding(ClaimStatus.CONTESTED)

    tier = _sufficient_tier(support, criteria)

    if tier is not None and not _any(pending, Verdict.CONTRADICTS):
        return ClaimStanding(ClaimStatus.SUPPORTED, tier)

    if not support and not _any(pending, Verdict.ENTAILS) and (against or rejected):
        return ClaimStanding(ClaimStatus.REFUTED)

    if evidence:
        return ClaimStanding(ClaimStatus.ANCHORED)

    return ClaimStanding(ClaimStatus.NOTED)


def _after_ruling(evidence: Sequence[Evidence], ruling: _Ruling | None) -> Sequence[Evidence]:
    """Drop the evidence a ruling overruled: what was decided before it, on the side that lost."""
    if ruling is None:
        return evidence

    overruled = Verdict.CONTRADICTS if ruling.kept else Verdict.ENTAILS

    return [item for item in evidence if item.verdict != overruled or item.decided_at > ruling.seq]


def _sufficient_tier(support: Sequence[Evidence], criteria: Criteria) -> int | None:
    """Return the highest tier at which ``support`` alone comes from enough sites, if any."""
    for tier in _TIERS_FROM_THE_TOP:
        if tier < criteria.required_tier:
            break

        if len({item.site for item in support if item.tier >= tier}) >= criteria.min_sources:
            return tier

    return None


def _any(evidence: Iterable[Evidence], verdict: Verdict) -> bool:
    return any(item.verdict == verdict for item in evidence)


def _latest_ruling(state: State, claim_id: str) -> _Ruling | None:
    for resolution in reversed(state.resolutions):
        if claim_id in resolution.claims:
            return _Ruling(resolution.seq, kept=claim_id in resolution.kept)

    return None

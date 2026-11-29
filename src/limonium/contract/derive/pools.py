"""Which claims share their evidence: those found to say the same thing, unless some of them were found to differ."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from ..state import PairJudgment, Relation, State


def equation_stands(state: State, a: str, b: str) -> bool:
    """Tell whether a finding that ``a`` and ``b`` say the same thing has not been revoked."""
    revoked_at = max((item.seq for item in state.revocations if (item.a, item.b) == (a, b)), default=0)

    return any(
        (item.a, item.b) == (a, b) and item.relation == Relation.EQUATED and item.seq > revoked_at
        for item in state.pair_judgments
    )


def claim_pools(state: State) -> dict[str, tuple[str, ...]]:
    """Map every claim to the claims whose evidence counts for it: itself and its standing equals.

    Claims found to be the same, at a tier that counts, share their evidence, and so do the equals of
    their equals. A group that contains a pair found to differ shares nothing: merging two claims
    that differ is the costlier mistake. A retracted claim shares with no one.
    """
    required_tier = state.opening.criteria.required_tier
    active = {claim_id for claim_id, claim in state.claims.items() if claim.retracted_at is None}
    standing = {pair: finding for pair, finding in _standing_findings(state).items() if active.issuperset(pair)}
    groups = _Groups(active)

    for (a, b), finding in standing.items():
        if finding.relation == Relation.EQUATED and finding.tier >= required_tier:
            groups.join(a, b)

    inconsistent = {
        groups.of(a)
        for (a, b), finding in standing.items()
        if finding.relation == Relation.DISTINGUISHED and groups.of(a) == groups.of(b)
    }
    members: dict[str, list[str]] = defaultdict(list)

    for claim_id in active:
        members[groups.of(claim_id)].append(claim_id)

    pools: dict[str, tuple[str, ...]] = {claim_id: (claim_id,) for claim_id in state.claims}

    for group, claim_ids in members.items():
        if group not in inconsistent:
            pools.update(dict.fromkeys(claim_ids, tuple(sorted(claim_ids))))

    return pools


def _standing_findings(state: State) -> dict[tuple[str, str], PairJudgment]:
    """Return, for each pair of claims, the finding that stands: the highest tier, then the latest."""
    revoked_at: dict[tuple[str, str], int] = {}

    for revocation in state.revocations:
        revoked_at[revocation.a, revocation.b] = revocation.seq

    standing: dict[tuple[str, str], PairJudgment] = {}

    for finding in state.pair_judgments:
        pair = (finding.a, finding.b)

        if finding.relation == Relation.EQUATED and finding.seq < revoked_at.get(pair, 0):
            continue

        current = standing.get(pair)

        if current is None or (finding.tier, finding.seq) > (current.tier, current.seq):
            standing[pair] = finding

    return standing


class _Groups:
    """Disjoint groups of claims that grow by joining two members."""

    def __init__(self, members: Iterable[str]) -> None:
        self._leader = {member: member for member in members}

    def of(self, member: str) -> str:
        """Return the identifier that stands for the group of ``member``."""
        leader = member

        while self._leader[leader] != leader:
            leader = self._leader[leader]

        return leader

    def join(self, a: str, b: str) -> None:
        """Make the groups of ``a`` and ``b`` one group."""
        self._leader[self.of(a)] = self.of(b)

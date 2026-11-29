"""Standing: what the facts of a state amount to under the task's criteria.

Nothing here is recorded. The standing of a claim or a question is computed from the state whenever
it is needed, so no actor can declare a claim supported.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from .criteria import ANCHOR_TIER, JUDGE_TIERS, Criteria
from .state import Claim, Link, PairJudgment, Question, Relation, State
from .vocabulary import Outcome, Polarity, Verdict


class ClaimStatus(StrEnum):
    """Where a claim stands. The first status that applies, in this order, is the claim's status."""

    RETRACTED = "retracted"
    STALE = "stale"
    CONTESTED = "contested"
    SUPPORTED = "supported"
    REFUTED = "refuted"
    ANCHORED = "anchored"
    NOTED = "noted"


@dataclass(frozen=True, slots=True)
class ClaimStanding:
    """The status of a claim. `tier` is set for a supported claim: the highest tier that suffices."""

    status: ClaimStatus
    tier: int | None = None


class QuestionStatus(StrEnum):
    """Where a question stands. An answered question becomes unsettled when its claims stop being citable."""

    OPEN = "open"
    ANSWERED = "answered"
    UNSETTLED = "unsettled"
    ABANDONED = "abandoned"
    MERGED = "merged"


@dataclass(frozen=True, slots=True)
class QuestionStanding:
    """The status of a question and how the search for it is going.

    `attempts` counts the queries issued for the question. `steps_without_progress` counts the steps
    since one of them last returned a document new to the task, or since the question was opened.
    """

    status: QuestionStatus
    attempts: int
    steps_without_progress: int


@dataclass(frozen=True, slots=True)
class LiveLink:
    """A quote that a URL still serves: the link, that URL, and the verdict that decides the quote."""

    link: Link
    url: str
    verdict: str


@dataclass(frozen=True, slots=True)
class _Evidence:
    """What one live link does to its claim, at which tier, decided at which position, by which site."""

    verdict: str
    tier: int
    decided_at: int
    site: str


@dataclass(frozen=True, slots=True)
class _Ruling:
    """The latest resolution that names a claim, and whether the claim was kept."""

    seq: int
    kept: bool


_PROPOSED_VERDICT = {Polarity.SUPPORT: Verdict.ENTAILS, Polarity.REFUTE: Verdict.CONTRADICTS}
_TIERS_FROM_THE_TOP = sorted((ANCHOR_TIER, *JUDGE_TIERS), reverse=True)
_CLOSED_STATUS = {Outcome.ABANDONED: QuestionStatus.ABANDONED, Outcome.MERGED: QuestionStatus.MERGED}


def live_url(state: State, text_blob: str) -> str | None:
    """Return the URL that serves ``text_blob`` now, or None if no URL serves it any more.

    A text found at several URLs is taken from the first that still serves it, in the order the text
    was extracted and fetched.
    """
    for raw_blob in state.texts.get(text_blob, ()):
        for url in state.raws.get(raw_blob, ()):
            if raw_blob not in state.sources[url].dead:
                return url

    return None


def live_site(state: State, text_blob: str) -> str | None:
    """Return the site that serves ``text_blob`` now, or None if no URL serves it any more.

    A text found at several URLs counts for one site: that of the URL it is taken from.
    """
    url = live_url(state, text_blob)

    return None if url is None else state.sources[url].site


def live_links(state: State, claim_id: str) -> tuple[LiveLink, ...]:
    """Return the quotes anchored to a claim that a URL still serves, in the order they were anchored.

    The verdict of a quote is the one that decides it: a judge's, and without one, what the quote
    was proposed as.
    """
    claim = state.claims[claim_id]
    found = []

    for link in claim.links:
        url = live_url(state, link.span.text_blob)

        if url is not None:
            found.append(LiveLink(link, url, _evidence_of(claim, link, state.sources[url].site).verdict))

    return tuple(found)


def live_contents(state: State, url: str) -> tuple[str, ...]:
    """Return the raw blobs that ``url`` was fetched with and is not known to have replaced."""
    source = state.sources.get(url)

    if source is None:
        return ()

    return tuple(raw_blob for raw_blob, urls in state.raws.items() if url in urls and raw_blob not in source.dead)


def claim_standings(state: State) -> dict[str, ClaimStanding]:
    """Return the standing of every claim of ``state`` under the task's criteria."""
    criteria = state.opening.criteria
    evidence = {claim_id: _live_evidence(state, claim) for claim_id, claim in state.claims.items()}
    pools = _pools(state)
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


def question_standings(state: State) -> dict[str, QuestionStanding]:
    """Return the standing of every question of ``state``."""
    citable = citable_claims(state)
    attempts: Counter[str] = Counter()
    last_progress: dict[str, int] = {}

    for query in state.queries.values():
        for issue in query.issues:
            if issue.for_question is None:
                continue

            attempts[issue.for_question] += 1

            if issue.returned is not None and issue.returned.n_new > 0:
                earlier = last_progress.get(issue.for_question, 0)
                last_progress[issue.for_question] = max(earlier, issue.returned.step)

    return {
        question_id: QuestionStanding(
            status=_question_status(question, citable),
            attempts=attempts[question_id],
            steps_without_progress=state.step - max(question.step, last_progress.get(question_id, 0)),
        )
        for question_id, question in state.questions.items()
    }


def equation_stands(state: State, a: str, b: str) -> bool:
    """Tell whether a finding that ``a`` and ``b`` say the same thing has not been revoked."""
    revoked_at = max((item.seq for item in state.revocations if (item.a, item.b) == (a, b)), default=0)

    return any(
        (item.a, item.b) == (a, b) and item.relation == Relation.EQUATED and item.seq > revoked_at
        for item in state.pair_judgments
    )


def _live_evidence(state: State, claim: Claim) -> list[_Evidence]:
    evidence = []

    for link in claim.links:
        site = live_site(state, link.span.text_blob)

        if site is not None:
            evidence.append(_evidence_of(claim, link, site))

    return evidence


def _evidence_of(claim: Claim, link: Link, site: str) -> _Evidence:
    judgments = [judgment for judgment in claim.judgments if judgment.span_id == link.span_id]

    if not judgments:
        return _Evidence(_PROPOSED_VERDICT[Polarity(link.polarity)], ANCHOR_TIER, link.seq, site)

    deciding = max(judgments, key=lambda judgment: (judgment.tier, judgment.seq))

    return _Evidence(deciding.verdict, deciding.tier, deciding.seq, site)


def _standing_of_evidence(evidence: Sequence[_Evidence], ruling: _Ruling | None, criteria: Criteria) -> ClaimStanding:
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


def _after_ruling(evidence: Sequence[_Evidence], ruling: _Ruling | None) -> Sequence[_Evidence]:
    """Drop the evidence a ruling overruled: what was decided before it, on the side that lost."""
    if ruling is None:
        return evidence

    overruled = Verdict.CONTRADICTS if ruling.kept else Verdict.ENTAILS

    return [item for item in evidence if item.verdict != overruled or item.decided_at > ruling.seq]


def _sufficient_tier(support: Sequence[_Evidence], criteria: Criteria) -> int | None:
    """Return the highest tier at which ``support`` alone comes from enough sites, if any."""
    for tier in _TIERS_FROM_THE_TOP:
        if tier < criteria.required_tier:
            break

        if len({item.site for item in support if item.tier >= tier}) >= criteria.min_sources:
            return tier

    return None


def _any(evidence: Iterable[_Evidence], verdict: Verdict) -> bool:
    return any(item.verdict == verdict for item in evidence)


def _latest_ruling(state: State, claim_id: str) -> _Ruling | None:
    for resolution in reversed(state.resolutions):
        if claim_id in resolution.claims:
            return _Ruling(resolution.seq, kept=claim_id in resolution.kept)

    return None


def _pools(state: State) -> dict[str, tuple[str, ...]]:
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


def _question_status(question: Question, citable: frozenset[str]) -> QuestionStatus:
    closure = question.closure

    if closure is None:
        return QuestionStatus.OPEN

    if closure.outcome != Outcome.ANSWERED:
        return _CLOSED_STATUS[Outcome(closure.outcome)]

    if set(closure.by_claims) <= citable:
        return QuestionStatus.ANSWERED

    return QuestionStatus.UNSETTLED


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

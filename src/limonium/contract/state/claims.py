"""The records of claims: quotes and verdicts, findings on pairs of claims, rulings, and hypotheses."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ..canonical import CanonicalValue
from ..ids import Span


class Relation(StrEnum):
    """What a judge found two claims to be."""

    EQUATED = "equated"
    DISTINGUISHED = "distinguished"


@dataclass(frozen=True, slots=True)
class Link:
    """A quote found in a stored text and proposed as support for, or against, a claim."""

    span: Span
    span_id: str
    polarity: str
    match: str
    seq: int


@dataclass(frozen=True, slots=True)
class Judgment:
    """A judge's verdict on what a span does to a claim."""

    span_id: str
    verdict: str
    tier: int
    seq: int


@dataclass(frozen=True, slots=True)
class Claim:
    """A claim with the quotes anchored to it and the verdicts on them."""

    text: str
    seq: int
    key: CanonicalValue | None = None
    for_question: str | None = None
    as_of: str | None = None
    retracted_at: int | None = None
    links: tuple[Link, ...] = ()
    judgments: tuple[Judgment, ...] = ()


@dataclass(frozen=True, slots=True)
class PairJudgment:
    """A judge's finding that claims `a` and `b` say the same thing, or do not."""

    a: str
    b: str
    relation: str
    tier: int
    seq: int


@dataclass(frozen=True, slots=True)
class Revocation:
    """The withdrawal of every earlier finding that `a` and `b` say the same thing."""

    a: str
    b: str
    seq: int


@dataclass(frozen=True, slots=True)
class Resolution:
    """A ruling on conflicting evidence: of `claims`, those in `kept` stand."""

    claims: tuple[str, ...]
    kept: tuple[str, ...]
    seq: int


@dataclass(frozen=True, slots=True)
class Lead:
    """A claim of an earlier task that a hypothesis was imported from."""

    from_task: str
    claim_id: str
    seq: int


@dataclass(frozen=True, slots=True)
class Hypothesis:
    """Something worth checking that is not evidence."""

    text: str
    origin: str
    seq: int
    leads: tuple[Lead, ...] = ()

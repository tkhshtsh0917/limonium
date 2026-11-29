"""The state of a task: the facts its log has established so far.

A state is what folding a log leaves behind. It holds no verdict of its own: whether a claim is
supported is derived from these facts and the task's criteria, in `derive`. The values inside the
tables are immutable, so a copy of a state shares them safely.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass, field, fields, is_dataclass, replace
from enum import StrEnum
from typing import Any, cast

from .canonical import CanonicalValue
from .criteria import Criteria
from .hashing import digest_of
from .ids import Span
from .version import CONTRACT_VERSION


class Relation(StrEnum):
    """What a judge found two claims to be."""

    EQUATED = "equated"
    DISTINGUISHED = "distinguished"


@dataclass(frozen=True, slots=True)
class Opening:
    """What `TASK_OPENED` fixed for the whole task."""

    question_text: str
    config_hash: str
    seed: int
    criteria: Criteria
    versions: CanonicalValue
    parent: CanonicalValue | None = None


@dataclass(frozen=True, slots=True)
class Source:
    """A URL: the site it belongs to, and the content it was found to serve no longer."""

    site: str
    dead: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Closure:
    """The latest closing of a question."""

    outcome: str
    seq: int
    by_claims: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Question:
    """A question the task tries to answer, opened at `seq` during `step`."""

    text: str
    seq: int
    step: int
    parent: str | None = None
    closure: Closure | None = None


@dataclass(frozen=True, slots=True)
class Return:
    """What one issue of a query brought back: how many results, and how many new to the task."""

    seq: int
    step: int
    n_results: int
    n_new: int


@dataclass(frozen=True, slots=True)
class Issue:
    """One time a query was issued, and its results once they are in."""

    seq: int
    step: int
    for_question: str | None = None
    returned: Return | None = None


@dataclass(frozen=True, slots=True)
class Query:
    """A query, with every time it was issued, in order."""

    text: str
    tool: str
    issues: tuple[Issue, ...] = ()


@dataclass(frozen=True, slots=True)
class DeadEnd:
    """A question or a query that was found to lead nowhere."""

    reason_text: str
    seq: int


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


@dataclass(frozen=True, slots=True)
class Answer:
    """The answer the task committed to, and the claims it cites."""

    answer_blob: str
    seq: int
    cited: tuple[str, ...] = ()


@dataclass(slots=True)
class State:
    """Everything the log of `task` has established up to position `seq`.

    Tables are keyed by identifier and keep the order of recording. `facts` holds the identifiers of
    the facts recorded so far. `raws` maps a raw blob to the URLs it was fetched from, `texts` a text
    blob to the raw blobs it was extracted from, and `seen_urls` holds every URL a query has returned.

    Use `fold` to build a state and `advance` to change it. A state reached any other way may break
    the invariants that derivation relies on.
    """

    task: str
    opening: Opening
    seq: int
    step: int
    sealed: bool = False
    stops_requested: int = 0
    stops_vetoed: int = 0
    stop_pending: bool = False
    answer: Answer | None = None
    facts: set[str] = field(default_factory=set)
    sources: dict[str, Source] = field(default_factory=dict)
    raws: dict[str, tuple[str, ...]] = field(default_factory=dict)
    texts: dict[str, tuple[str, ...]] = field(default_factory=dict)
    seen_urls: set[str] = field(default_factory=set)
    questions: dict[str, Question] = field(default_factory=dict)
    queries: dict[str, Query] = field(default_factory=dict)
    dead_ends: dict[str, DeadEnd] = field(default_factory=dict)
    claims: dict[str, Claim] = field(default_factory=dict)
    pair_judgments: list[PairJudgment] = field(default_factory=list)
    revocations: list[Revocation] = field(default_factory=list)
    resolutions: list[Resolution] = field(default_factory=list)
    hypotheses: dict[str, Hypothesis] = field(default_factory=dict)

    def copy(self) -> State:
        """Return a state that advances independently of this one."""
        tables: dict[str, Any] = {}

        for spec in fields(self):
            value = getattr(self, spec.name)

            if isinstance(value, dict | set | list):
                tables[spec.name] = type(value)(value)

        return replace(self, **tables)


def state_document(state: State) -> CanonicalValue:
    """Render ``state`` as a canonical value.

    A record becomes an object of its fields, a field without a value is left out, a set becomes a
    list in increasing order, and a table keeps its keys. Two implementations of the contract render
    the same state as the same value.
    """
    return {"v": CONTRACT_VERSION, **_fields_of(state)}


def state_hash(state: State) -> str:
    """Identify ``state`` by the digest of its document."""
    return digest_of(state_document(state))


def _fields_of(record: object) -> dict[str, CanonicalValue]:
    members = ((spec.name, getattr(record, spec.name)) for spec in fields(record))  # type: ignore[arg-type]

    return {name: _plain(value) for name, value in members if value is not None}


def _plain(value: object) -> CanonicalValue:
    if is_dataclass(value):
        return _fields_of(value)

    if isinstance(value, Mapping):
        return {name: _plain(item) for name, item in value.items()}

    if isinstance(value, Set):
        return sorted(cast(Set[str], value))

    if isinstance(value, Sequence) and not isinstance(value, str):
        return [_plain(item) for item in value]

    return cast(CanonicalValue, value)

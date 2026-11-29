"""The state of a task: the tables that folding a log fills."""

from __future__ import annotations

from dataclasses import dataclass, field, fields, replace
from typing import Any

from .claims import Claim, Hypothesis, PairJudgment, Resolution, Revocation
from .search import DeadEnd, Query, Question
from .task import Answer, Opening, Source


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

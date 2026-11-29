"""Rewards: what each step of a task earned, computed from its log.

A reward is never stored. Each step earns the sum, over a handful of terms, of a weight times a
quantity read off the log. What a step earned depends on the log up to the end of that step only, so
the rewards of a prefix of a log are the first rewards of the whole log.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import asdict, dataclass
from itertools import groupby
from typing import cast

from .accounting import DEFAULT_PRICES, Prices, usage
from .contract import Entry, OpType, State, advance, begin, live_links, norm_v1
from .gates import progress
from .ports import BlobStore, TokenCounter


@dataclass(frozen=True, slots=True)
class Weights:
    """What one unit of each term is worth. A weight of 0 turns a term off; a term that should cost gets a negative weight.

    `outcome` weighs the grade of the answer, `evidence` each source of the known evidence that
    comes to be quoted, `progress` each point the task moves forward, `cost` each unit the model
    call costs, `searches` each search, `repeated_searches` each search for a query issued before,
    and `vetoed_stops` each request to stop that was turned down.
    """

    outcome: int = 1
    evidence: int = 0
    progress: int = 0
    cost: int = 0
    searches: int = 0
    repeated_searches: int = 0
    vetoed_stops: int = 0


@dataclass(frozen=True, slots=True)
class Labels:
    """What is known about a task from outside its log.

    `grade` gives the committed answer a number of points. `evidence` holds the URLs of the sources
    that are known to bear on the task.
    """

    grade: Callable[[str], int] | None = None
    evidence: Collection[str] = ()


@dataclass(frozen=True, slots=True)
class StepReward:
    """What a step earned: the quantity of every term, each quantity times its weight, and their sum."""

    step: int
    reward: int
    quantities: Mapping[str, int]
    terms: Mapping[str, int]


DEFAULT_WEIGHTS = Weights()
NO_LABELS = Labels()


def exact_match(*answers: str) -> Callable[[str], int]:
    """Return a grade of 1 for an answer that equals one of ``answers`` once both are normalized, and 0 otherwise."""
    accepted = {norm_v1(answer) for answer in answers}

    return lambda answer: int(norm_v1(answer) in accepted)


def rewards(
    entries: Sequence[Entry],
    blobs: BlobStore,
    weights: Weights = DEFAULT_WEIGHTS,
    labels: Labels = NO_LABELS,
    prices: Prices = DEFAULT_PRICES,
    counter: TokenCounter | None = None,
) -> list[StepReward]:
    """Return what each step of the log ``entries`` earned, one reward for every step the policy model was called in.

    Raises:
        BlobNotFound: if a context, an output or the answer that the log names is not in ``blobs``.
    """
    cost = {call.step: call.cost for call in usage(entries, blobs, prices, counter).calls}
    worth = asdict(weights)
    state = begin(entries[0])
    earned = []

    for step, during in groupby(entries[1:], key=lambda entry: entry.op.step):
        before = _standing(state, labels)
        counts: Counter[str] = Counter()

        for entry in during:
            counts.update(_counted(state, entry, blobs, labels))
            advance(state, entry)

        if step in cost:
            after = _standing(state, labels)
            quantities = {
                "outcome": counts["outcome"],
                "evidence": after["evidence"] - before["evidence"],
                "progress": after["progress"] - before["progress"],
                "cost": cost[step],
                "searches": counts["searches"],
                "repeated_searches": counts["repeated_searches"],
                "vetoed_stops": counts["vetoed_stops"],
            }
            terms = {term: worth[term] * quantity for term, quantity in quantities.items()}
            earned.append(StepReward(step, sum(terms.values()), quantities, terms))

    return earned


def _standing(state: State, labels: Labels) -> dict[str, int]:
    """Return the quantities that a step is rewarded for moving: they are counted before and after it."""
    return {"progress": progress(state), "evidence": len(_quoted_evidence(state, labels.evidence))}


def _quoted_evidence(state: State, evidence: Collection[str]) -> set[str]:
    """Return the URLs of ``evidence`` that a claim still standing quotes from, in a text they still serve."""
    quoted: set[str] = set()

    for claim_id, claim in state.claims.items():
        if claim.retracted_at is None:
            for live in live_links(state, claim_id):
                quoted.update(_serving(state, live.link.span.text_blob).intersection(evidence))

    return quoted


def _serving(state: State, text_blob: str) -> set[str]:
    """Return every URL that serves ``text_blob`` now."""
    return {
        url
        for raw_blob in state.texts[text_blob]
        for url in state.raws[raw_blob]
        if raw_blob not in state.sources[url].dead
    }


def _counted(state: State, entry: Entry, blobs: BlobStore, labels: Labels) -> dict[str, int]:
    """Return what ``entry`` adds to the counts of its step, given the state just before it."""
    op = entry.op

    if op.type is OpType.QUERY_ISSUED:
        return {"searches": 1, "repeated_searches": int(cast(str, op.body["query_id"]) in state.queries)}

    if op.type is OpType.STOP_VETOED:
        return {"vetoed_stops": 1}

    if op.type is OpType.ANSWER_COMMITTED and labels.grade is not None:
        return {"outcome": labels.grade(blobs.get(cast(str, op.body["answer_blob"])).decode("utf-8"))}

    return {}

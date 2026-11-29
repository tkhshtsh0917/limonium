"""Computing what each step of a log earned."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from itertools import groupby

from ..accounting import DEFAULT_PRICES, Prices, usage
from ..contract import Entry, advance, begin
from ..ports import BlobStore, TokenCounter
from .quantities import counted_quantities, standing_quantities
from .terms import DEFAULT_WEIGHTS, NO_LABELS, Labels, StepReward, Weights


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
        before = standing_quantities(state, labels)
        counts: Counter[str] = Counter()

        for entry in during:
            counts.update(counted_quantities(state, entry, blobs, labels))
            advance(state, entry)

        if step in cost:
            after = standing_quantities(state, labels)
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

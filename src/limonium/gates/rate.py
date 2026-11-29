"""The rate detector: a question's last searches against what searching brings the task, in progress per cost."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from ..accounting import DEFAULT_PRICES, ByteEstimate, Prices, usage
from ..contract import (
    Entry,
    OpType,
    advance,
    begin,
)
from ..ports import TaskView, TokenCounter
from .progress import _pending, progress, question_progress


@dataclass(frozen=True, slots=True)
class _Search:
    """A search for a question: the step it was issued in, and how far the question had come just before."""

    step: int
    before: int


class RateDetection:
    """Finds a question exhausted when its last searches brought less, for their cost, than searching brings the task.

    Only searches that were read count: those issued before the last step, so that the model has had
    a step to use what they returned. A question's last searches are compared with all searches of
    the task, in progress per cost of the steps that issued them. Once more than half of the steps
    are taken, the bar is raised. Searches that brought nothing at all are exhausted whatever the bar.
    """

    def __init__(
        self,
        counter: TokenCounter | None = None,
        prices: Prices = DEFAULT_PRICES,
        window: int = 3,
        late_factor: int = 2,
    ) -> None:
        self._counter = counter or ByteEstimate()
        self._prices = prices
        self._window = window
        self._late_factor = late_factor
        self.name = f"rate@0+w{window}+late{late_factor}+rho{prices.uncached}+out{prices.output}+{self._counter.name}"

    def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
        """Return the pending questions whose last searches fall short, as step ``step`` begins."""
        state = view.state
        taken = step - 1
        cost = {call.step: call.cost for call in usage(view.entries, view.blobs, self._prices, self._counter).calls}
        searches = _read_searches(view.entries, taken)
        spent = sum(cost.get(at, 0) for at in {search.step for found in searches.values() for search in found})
        bar = progress(state) * (self._late_factor if 2 * taken > max_steps else 1)
        flagged = set()

        for question in _pending(state):
            last = searches[question][-self._window :]

            if len(last) < self._window:
                continue

            gained = question_progress(state, question) - last[0].before
            paid = sum(cost.get(at, 0) for at in {search.step for search in last})

            # Progress per cost is compared by cross-multiplying, so that only integers are involved.
            if gained <= 0 or gained * spent < bar * paid:
                flagged.add(question)

        return frozenset(flagged)


def _read_searches(entries: Sequence[Entry], taken: int) -> dict[str | None, list[_Search]]:
    """Return the searches issued before step ``taken``, by the question they were for, in order.

    Searches for no question are kept under None: they cost the task something too.
    """
    state = begin(entries[0])
    searches: dict[str | None, list[_Search]] = defaultdict(list)

    for entry in entries[1:]:
        if entry.op.type is OpType.QUERY_ISSUED and entry.op.step < taken:
            question = entry.op.body.get("for_question")
            before = 0 if question is None else question_progress(state, str(question))
            searches[None if question is None else str(question)].append(_Search(entry.op.step, before))

        advance(state, entry)

    return searches

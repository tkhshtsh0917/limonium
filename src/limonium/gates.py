"""Gates: how far a task has come, when a search has run dry, and what holds an answer back.

Nothing here is recorded. Each function reads a state or a log, and gives the same answer whenever
it is asked again at the same point.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from .accounting import DEFAULT_PRICES, ByteEstimate, Prices, usage
from .contract import (
    ClaimStatus,
    Entry,
    OpType,
    QuestionStatus,
    State,
    Verdict,
    advance,
    begin,
    citable_claims,
    claim_standings,
    live_links,
    question_standings,
)
from .ports import TaskView, TokenCounter

# Why a request to stop is turned down.
UNKNOWN_REFERENCE = "unknown_reference"
CITED_NOT_CITABLE = "cited_not_citable"
REQUIRED_OPEN = "required_open"
CONFLICT_BLOCKING = "conflict_blocking"

# What a step forward is worth. Provisional: not measured.
_PER_QUOTE = 1
_PER_CITABLE_CLAIM = 2
_PER_ANSWERED_QUESTION = 4

_DECIDED = (Verdict.ENTAILS, Verdict.CONTRADICTS)
_PENDING = (QuestionStatus.OPEN, QuestionStatus.UNSETTLED)


def progress(state: State) -> int:
    """Return how far a task has come: a number that grows with quotes, citable claims and answered questions.

    The number can fall: a claim that is withdrawn, or a source that changes, takes back what it added.
    """
    standings = question_standings(state)
    answered = [question for question in state.questions if standings[question].status is QuestionStatus.ANSWERED]

    return _worth(state, list(state.claims), answered)


def question_progress(state: State, question_id: str) -> int:
    """Return how far one question has come, counting its claims and those of its parts that are answered."""
    standings = question_standings(state)
    claims = [claim_id for claim_id, claim in state.claims.items() if claim.for_question == question_id]
    answered = [
        part
        for part, question in state.questions.items()
        if question.parent == question_id and standings[part].status is QuestionStatus.ANSWERED
    ]

    return _worth(state, claims, answered)


def objections(state: State, cited: Collection[str], exhausted: Collection[str]) -> list[str]:
    """Return what speaks against committing an answer now, apart from the standing of the claims it cites.

    An answer waits while a question the task was opened with is still pending, and while a claim is
    contested on a question that a cited claim belongs to. A question in ``exhausted``, whose search
    has run dry, holds an answer back no longer.
    """
    required = [
        question_id
        for question_id in _pending(state)
        if state.questions[question_id].step == 0
        and state.questions[question_id].parent is not None
        and question_id not in exhausted
    ]

    rests_on = {state.claims[claim_id].for_question for claim_id in cited} - {None, *exhausted}
    standings = claim_standings(state)
    contested = [
        claim_id
        for claim_id, claim in state.claims.items()
        if standings[claim_id].status is ClaimStatus.CONTESTED and claim.for_question in rests_on
    ]

    reasons = []

    if required:
        reasons.append(REQUIRED_OPEN)

    if contested:
        reasons.append(CONFLICT_BLOCKING)

    return reasons


class NoDetection:
    """Finds no search exhausted: what the detectors are compared with."""

    name = "none@0"

    def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
        """Return no question."""
        return frozenset()


class WindowDetection:
    """Finds a question exhausted when none of its last searches returned a document new to the task."""

    def __init__(self, window: int = 3) -> None:
        self._window = window
        self.name = f"window@0+w{window}"

    def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
        """Return the pending questions whose last searches all came back with nothing new."""
        returned: dict[str, list[tuple[int, int]]] = defaultdict(list)

        for query in view.state.queries.values():
            for issue in query.issues:
                if issue.for_question is not None and issue.returned is not None:
                    returned[issue.for_question].append((issue.seq, issue.returned.n_new))

        return frozenset(
            question
            for question in _pending(view.state)
            if len(returned[question]) >= self._window
            and not any(n_new for _, n_new in sorted(returned[question])[-self._window :])
        )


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


def _worth(state: State, claims: Sequence[str], answered: Sequence[str]) -> int:
    standing = [claim_id for claim_id in claims if state.claims[claim_id].retracted_at is None]
    quotes = sum(live.verdict in _DECIDED for claim_id in standing for live in live_links(state, claim_id))
    citable = citable_claims(state).intersection(claims)

    return _PER_QUOTE * quotes + _PER_CITABLE_CLAIM * len(citable) + _PER_ANSWERED_QUESTION * len(answered)


def _pending(state: State) -> list[str]:
    """Return the questions still to be settled, in the order they were opened."""
    standings = question_standings(state)

    return [question for question in state.questions if standings[question].status in _PENDING]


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

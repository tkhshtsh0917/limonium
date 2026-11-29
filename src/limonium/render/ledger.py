"""The renderer `ledger@0`: the context shows where the task stands, not how it got there.

A context has three parts. The head never changes: the guide and the question. The settled part
holds the questions that are closed, with the claims they were closed by; it grows by appending, so
that a provider can read it from its cache, and it is rewritten only by the rule in `settled`. The
working part changes with every step: the open questions with their claims and quotes, the other
claims, ideas, the searches so far, and the last step as it happened.

Only the last step is shown as history: what the model wrote last, and what followed. What an
earlier step established is in the state; what it did not establish is gone from the context, though
never from the log.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import takewhile
from typing import Any, cast

from ..accounting import DEFAULT_PRICES, ByteEstimate, Prices
from ..contract import (
    CanonicalValue,
    ClaimStanding,
    ClaimStatus,
    Entry,
    LiveLink,
    OpType,
    QuestionStanding,
    QuestionStatus,
    State,
    Verdict,
    claim_standings,
    live_links,
    question_standings,
)
from ..kernel import quote_limits_of
from ..ports import Rendered, TaskView, TokenCounter
from ..symbols import Symbols
from .excerpt import excerpt, shares
from .guide import guide
from .history import document_text, step_lines, whole
from .select import Candidate, greedy, ranked
from .settled import Carried, Rewrite, settle

# How the budget is shared out, how much a rewrite of the settled part keeps, and what a quote
# weighs when its claim is in dispute or belongs to an open question. Provisional: none of these
# has been measured.
_OBSERVATION_PERCENT = 40
_QUOTES_PERCENT = 20
_QUOTED_CONCLUSIONS = 2
_FOCUS_WEIGHT = 4
_WEIGHT = 1

_FULL = "full"
_BRIEF = "brief"

_OPEN_WORDS = {
    QuestionStatus.OPEN: "open",
    QuestionStatus.UNSETTLED: "open again, a claim it was closed by no longer holds",
}
_CLOSED_WORDS = {
    QuestionStatus.ANSWERED: "answered",
    QuestionStatus.ABANDONED: "given up",
    QuestionStatus.MERGED: "merged",
}
_CLAIM_WORDS = {
    ClaimStatus.SUPPORTED: "supported, can be cited",
    ClaimStatus.ANCHORED: "quoted, cannot be cited yet",
    ClaimStatus.NOTED: "no quote yet",
    ClaimStatus.CONTESTED: "contested",
    ClaimStatus.REFUTED: "refuted",
    ClaimStatus.STALE: "its source has changed",
}
_SIGNS = {Verdict.ENTAILS: "+", Verdict.CONTRADICTS: "-"}
_NONE_OPEN = "No question is open. Before you answer, check that the questions cover what the task asks."
_RUNNING_DRY = "  The last searches for this question brought little. Try another way to find it, or close it."

_Layout = list[tuple[str, str]]


class Selection(StrEnum):
    """How the quotes to show are chosen when not all of them fit."""

    GREEDY = "greedy"
    RANKED = "ranked"


@dataclass(frozen=True, slots=True)
class _Quotes:
    """The quotes of a claim that are shown, and how many are not."""

    shown: list[LiveLink]
    hidden: int


@dataclass(frozen=True, slots=True)
class _Scene:
    """A task at the moment it is rendered: its state, with the standings and symbols that follow from it."""

    view: TaskView
    names: dict[str, str]
    claims: dict[str, ClaimStanding]
    questions: dict[str, QuestionStanding]

    @classmethod
    def of(cls, view: TaskView) -> _Scene:
        state = view.state

        return cls(view, Symbols.of(state).names(), claim_standings(state), question_standings(state))

    @property
    def state(self) -> State:
        return self.view.state

    def open_questions(self) -> list[str]:
        """Return the questions still to be answered, in the order they were opened."""
        return [question for question, standing in self.questions.items() if standing.status in _OPEN_WORDS]

    def closed_questions(self) -> list[str]:
        """Return the questions that are closed and stay closed, in the order they were closed."""
        closed = [question for question, standing in self.questions.items() if standing.status in _CLOSED_WORDS]

        return sorted(closed, key=lambda question: self._closing(question)[0])

    def closing_claims(self, question_id: str) -> list[str]:
        """Return the claims a question was closed by, in the order they were noted."""
        by_claims = self._closing(question_id)[1]

        return [claim for claim in self.state.claims if claim in by_claims]

    def quoted(self, live: LiveLink) -> str:
        """Return a quote as it is shown: its words on one line, and where they stand."""
        span = live.link.span
        words = self.view.blobs.get(span.text_blob)[span.start : span.end].decode("utf-8").split()

        return f'"{" ".join(words)}" ({live.url})'

    def _closing(self, question_id: str) -> tuple[int, tuple[str, ...]]:
        closure = self.state.questions[question_id].closure

        return (0, ()) if closure is None else (closure.seq, closure.by_claims)


class Ledger:
    """Shows the state of a task: what is settled, what is open, what was tried, and the last step."""

    def __init__(
        self,
        counter: TokenCounter | None = None,
        selection: Selection = Selection.GREEDY,
        rewrite: Rewrite = Rewrite.BREAK_EVEN,
        prices: Prices = DEFAULT_PRICES,
    ) -> None:
        self._counter = counter or ByteEstimate()
        self._selection = selection
        self._rewrite = rewrite
        self._uncached_price = prices.uncached
        self.name = f"ledger@0+{selection.value}+{rewrite.value}+rho{prices.uncached}+{self._counter.name}"

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the state of ``view`` as a context that aims at ``budget`` tokens.

        Quotes, the documents of the last step and the settled part give way to the budget. Questions,
        claims and what the model wrote do not, so a context can exceed a budget that is too small.
        """
        scene = _Scene.of(view)
        closed = scene.closed_questions()
        concluded = {claim for question in closed for claim in scene.closing_claims(question)}
        head = f"{guide(quote_limits_of(view.state, view.blobs))}\nQuestion: {view.state.opening.question_text}\n"
        working = self._working(scene, concluded, budget * _QUOTES_PERCENT // 100)
        last = self._last_step(scene, budget * _OBSERVATION_PERCENT // 100)

        def fits(settled: str) -> bool:
            return self._counter.count(head + settled + working + last) <= budget

        settled, memo = self._settled(scene, closed, fits)
        text = head + settled + working + last

        return Rendered(text, self._counter.count(text), memo)

    def _settled(
        self, scene: _Scene, closed: Sequence[str], fits: Callable[[str], bool]
    ) -> tuple[str, CanonicalValue | None]:
        """Return the settled part, in a form that fits if there is one, and the memo to find it again by."""
        if not closed:
            return "", None

        def text_of(layout: _Layout) -> str:
            return _section("Settled", [_conclusion(scene, question, form) for question, form in layout])

        remembered, paid = self._remembered(scene.view.entries)
        known = {question for question, _ in remembered}
        compact = _compact(scene, closed)
        carried_on = [*remembered, *((question, _FULL) for question in closed if question not in known)]
        carried = None

        if known.issubset(closed):
            before = text_of(remembered)
            carried = Carried(before, text_of(carried_on)[len(before) :], paid)

        choice = settle(carried, text_of(compact), self._rewrite, self._uncached_price, self._counter)
        minimal = [(question, _BRIEF) for question in closed]
        options = [
            (choice.text, compact if choice.compacted else carried_on, choice.paid),
            (text_of(compact), compact, 0),
            (text_of(minimal), minimal, 0),
        ]
        text, layout, paid = next((option for option in options if fits(option[0])), options[-1])

        return text, {"paid": paid, "settled": [[question, form] for question, form in layout]}

    def _remembered(self, entries: Sequence[Entry]) -> tuple[_Layout, int]:
        """Return how this renderer laid the settled part out last time, and what carrying it has cost."""
        for entry in reversed(entries):
            body = entry.op.body

            if entry.op.type is OpType.VIEW_RENDERED and body["renderer"] == self.name:
                memo = cast("dict[str, Any]", body.get("memo", {"settled": [], "paid": 0}))

                return [(question, form) for question, form in memo["settled"]], memo["paid"]

        return [], 0

    def _working(self, scene: _Scene, concluded: set[str], quote_budget: int) -> str:
        state = scene.state
        open_questions = scene.open_questions()
        withdrawn = [claim for claim, standing in scene.claims.items() if standing.status is ClaimStatus.RETRACTED]
        active = [claim for claim in state.claims if claim not in concluded and claim not in withdrawn]
        quotes = self._quotes(scene, active, open_questions, quote_budget)
        questions: list[str] = []

        for question in open_questions:
            questions.append(_question_line(scene, question))

            if question in scene.view.exhausted:
                questions.append(_RUNNING_DRY)

            if question in state.dead_ends:
                questions.append(f"  Dead end: {state.dead_ends[question].reason_text}")

            for claim in active:
                if state.claims[claim].for_question == question:
                    questions.extend(_claim_lines(scene, claim, quotes[claim], "  "))

        others = [
            line
            for claim in active
            if state.claims[claim].for_question not in open_questions
            for line in _claim_lines(scene, claim, quotes[claim], "")
        ]

        if withdrawn:
            others.append("Withdrawn: " + ", ".join(scene.names[claim] for claim in withdrawn))

        ideas = [f"{scene.names[identifier]}: {idea.text}" for identifier, idea in state.hypotheses.items()]

        return "".join(
            [
                _section("Open questions", questions or [_NONE_OPEN]),
                _section("Other claims", others),
                _section("Ideas without a source", ideas),
                _section("Searches so far", _search_lines(state)),
            ]
        )

    def _quotes(
        self, scene: _Scene, claims: Sequence[str], open_questions: Sequence[str], budget: int
    ) -> dict[str, _Quotes]:
        """Choose, within ``budget`` tokens, the quotes to show for each of ``claims``."""
        evidence = {
            claim: [live for live in live_links(scene.state, claim) if live.verdict in _SIGNS] for claim in claims
        }
        candidates: list[Candidate] = []
        required: list[str] = []

        for claim, lives in evidence.items():
            status = scene.claims[claim].status
            pending = scene.state.claims[claim].for_question in open_questions
            weight = _FOCUS_WEIGHT if pending or status is ClaimStatus.CONTESTED else _WEIGHT
            first: dict[str, str] = {}

            for live in lives:
                candidates.append(
                    Candidate(_key(claim, live), claim, weight, self._counter.count(scene.quoted(live)), live.link.seq)
                )
                first.setdefault(live.verdict, _key(claim, live))

            if status is ClaimStatus.CONTESTED:
                required.extend(first.values())
            elif status is ClaimStatus.SUPPORTED and pending and Verdict.ENTAILS in first:
                required.append(first[Verdict.ENTAILS])

        if self._selection is Selection.GREEDY:
            chosen = greedy(candidates, required, budget)
        else:
            chosen = ranked(candidates, budget)

        keys = {candidate.key for candidate in chosen}
        quotes = {}

        for claim, lives in evidence.items():
            shown = [live for live in lives if _key(claim, live) in keys]
            quotes[claim] = _Quotes(shown, len(lives) - len(shown))

        return quotes

    def _last_step(self, scene: _Scene, allowance: int) -> str:
        """Return what the model wrote last and what followed, with the documents cut down to ``allowance`` tokens."""
        entries = scene.view.entries
        since = list(takewhile(lambda entry: not _is_policy_call(entry), reversed(entries)))

        if len(since) == len(entries):
            return ""

        last = entries[len(entries) - len(since) - 1 :]
        fetched = [cast(str, entry.op.body["raw_blob"]) for entry in last if entry.op.type is OpType.SOURCE_FETCHED]

        def account(shown: Callable[[str], str]) -> str:
            lines = [line for entry in last for line in step_lines(entry, scene.view, scene.names, shown)]

            return _section("Last step", lines)

        if self._counter.count(account(whole)) <= allowance:
            return account(whole)

        sizes = [self._counter.count(document_text(scene.view, raw_blob)) for raw_blob in fetched]
        allotted = iter(shares(sizes, allowance - self._counter.count(account(lambda _: ""))))
        terms = _search_terms(scene, last)

        return account(lambda text: excerpt(text, terms, next(allotted), self._counter))


def _is_policy_call(entry: Entry) -> bool:
    return entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == "policy"


def _section(title: str, lines: Sequence[str]) -> str:
    return f"\n{title}:\n" + "".join(f"{line}\n" for line in lines) if lines else ""


def _compact(scene: _Scene, closed: Sequence[str]) -> _Layout:
    """Lay the settled part out anew: the latest answers keep their quotes, the older ones lose them."""
    answered = [question for question in closed if scene.questions[question].status is QuestionStatus.ANSWERED]
    quoted = answered[-_QUOTED_CONCLUSIONS:]

    return [(question, _FULL if question in quoted else _BRIEF) for question in closed]


def _conclusion(scene: _Scene, question: str, form: str) -> str:
    """Return a closed question with the claims it was closed by, and in the full form a quote for each."""
    words = _CLOSED_WORDS[scene.questions[question].status]
    lines = [f"{scene.names[question]} ({words}): {scene.state.questions[question].text}"]

    for claim in scene.closing_claims(question):
        lines.append(f"  {scene.names[claim]}: {scene.state.claims[claim].text}")
        support = [live for live in live_links(scene.state, claim) if live.verdict == Verdict.ENTAILS]

        if form == _FULL and support:
            lines.append(f"    {scene.quoted(support[0])}")

    return "\n".join(lines)


def _question_line(scene: _Scene, question: str) -> str:
    standing = scene.questions[question]
    words = _OPEN_WORDS[standing.status]
    progress = f"searches: {standing.attempts}; steps without anything new: {standing.steps_without_progress}"

    return f"{scene.names[question]} ({words}; {progress}): {scene.state.questions[question].text}"


def _claim_lines(scene: _Scene, claim: str, quotes: _Quotes, indent: str) -> list[str]:
    words = _CLAIM_WORDS[scene.claims[claim].status]
    lines = [f"{indent}{scene.names[claim]} ({words}): {scene.state.claims[claim].text}"]

    lines.extend(f"{indent}  {_SIGNS[Verdict(live.verdict)]} {scene.quoted(live)}" for live in quotes.shown)

    if quotes.hidden:
        lines.append(f"{indent}  ({quotes.hidden} more quotes not shown)")

    return lines


def _search_lines(state: State) -> list[str]:
    lines = []

    for identifier, query in state.queries.items():
        returned = [issue.returned for issue in query.issues if issue.returned is not None]
        notes = [f"results: {returned[-1].n_results}, new: {returned[-1].n_new}"] if returned else []

        if len(query.issues) > 1:
            notes.append(f"searched {len(query.issues)} times")

        if identifier in state.dead_ends:
            notes.append(f"dead end: {state.dead_ends[identifier].reason_text}")

        lines.append(f"- {query.text} ({'; '.join(notes)})")

    return lines


def _search_terms(scene: _Scene, last: Sequence[Entry]) -> list[str]:
    """Return the words to look for in the documents of a step: those it searched for, or else those of the open questions."""
    searched = [cast(str, entry.op.body["text"]) for entry in last if entry.op.type is OpType.QUERY_ISSUED]
    asked = [scene.state.questions[question].text for question in scene.open_questions()]

    return [word for text in searched or asked for word in text.split()]


def _key(claim: str, live: LiveLink) -> str:
    return f"{claim}/{live.link.span_id}/{live.link.polarity}"

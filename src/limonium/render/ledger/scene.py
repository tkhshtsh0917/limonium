"""A task at the moment a ledger renders it, and how its sections are written."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ...contract import ClaimStanding, LiveLink, QuestionStanding, State, claim_standings, question_standings
from ...ports import TaskView
from ...symbols import Symbols
from .words import CLOSED_WORDS, OPEN_WORDS


@dataclass(frozen=True, slots=True)
class Scene:
    """A task at the moment it is rendered: its state, with the standings and symbols that follow from it."""

    view: TaskView
    names: dict[str, str]
    claims: dict[str, ClaimStanding]
    questions: dict[str, QuestionStanding]

    @classmethod
    def of(cls, view: TaskView) -> Scene:
        state = view.state

        return cls(view, Symbols.of(state).names(), claim_standings(state), question_standings(state))

    @property
    def state(self) -> State:
        return self.view.state

    def open_questions(self) -> list[str]:
        """Return the questions still to be answered, in the order they were opened."""
        return [question for question, standing in self.questions.items() if standing.status in OPEN_WORDS]

    def closed_questions(self) -> list[str]:
        """Return the questions that are closed and stay closed, in the order they were closed."""
        closed = [question for question, standing in self.questions.items() if standing.status in CLOSED_WORDS]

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


def section(title: str, lines: Sequence[str]) -> str:
    """Return a titled section of a context, or nothing when it has no lines."""
    return f"\n{title}:\n" + "".join(f"{line}\n" for line in lines) if lines else ""

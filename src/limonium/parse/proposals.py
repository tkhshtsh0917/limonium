"""What a model can propose in its output, as plain values."""

from __future__ import annotations

from dataclasses import dataclass

from ..contract import Polarity


@dataclass(frozen=True, slots=True)
class Quote:
    """A passage quoted for or against a claim."""

    text: str
    polarity: Polarity


@dataclass(frozen=True, slots=True)
class Note:
    """A claim to note, or, when `claim` refers to one, an existing claim to add quotes to."""

    text: str
    quotes: tuple[Quote, ...] = ()
    question: str | None = None
    claim: str | None = None
    label: str | None = None


@dataclass(frozen=True, slots=True)
class NewQuestion:
    """A question to open."""

    text: str
    parent: str | None = None


@dataclass(frozen=True, slots=True)
class Close:
    """A question to close: answered by `claims`, or abandoned when there are none."""

    question: str
    claims: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Retract:
    """A claim to withdraw."""

    claim: str
    reason: str


@dataclass(frozen=True, slots=True)
class Guess:
    """Something the model believes without evidence, worth checking."""

    text: str


@dataclass(frozen=True, slots=True)
class DeadEnd:
    """A question the model sees no way forward on."""

    question: str
    reason: str


@dataclass(frozen=True, slots=True)
class Search:
    """A query to run."""

    query: str
    question: str | None = None


@dataclass(frozen=True, slots=True)
class Open:
    """A URL to fetch."""

    url: str


@dataclass(frozen=True, slots=True)
class Answer:
    """A request to stop with this answer, citing these claims."""

    text: str
    cites: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Unparsed:
    """A stretch of output that looks like an element and could not be read."""

    fragment: str
    reason: str


Proposal = Note | NewQuestion | Close | Retract | Guess | DeadEnd | Search | Open | Answer | Unparsed

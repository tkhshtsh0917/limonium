"""The parser `tags@1`: from a model's output to the proposals it contains.

The output is free text with elements in angle brackets. Text outside elements is the model thinking
aloud and is ignored, and so is everything inside ``<think>``. What looks like an element but cannot
be read is reported, not guessed at.

The format belongs to this parser and its version, not to the contract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .contract import Polarity

PARSER = "tags@1"

_TAGS = "note|question|close|retract|hypothesis|dead_end|search|open|answer"
_THINKING = re.compile(r"<think>.*?</think\s*>", re.DOTALL)
_ELEMENT = re.compile(
    rf"<(?P<tag>{_TAGS})(?P<attributes>(?:\s+\w+=\"[^\"]*\")*)\s*(?:/>|>(?P<content>.*?)</(?P=tag)\s*>)",
    re.DOTALL,
)
_ATTRIBUTE = re.compile(r"(\w+)=\"([^\"]*)\"")
_QUOTE = re.compile(r"<(?P<polarity>support|refute)>(?P<quote>.*?)</(?P=polarity)\s*>", re.DOTALL)
_STRAY = re.compile(rf"</?(?:{_TAGS}|support|refute)\b[^>]*>?")
_FRAGMENT_LENGTH = 80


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

MALFORMED = "malformed_element"
MISSING_ATTRIBUTE = "missing_attribute"
EMPTY = "empty_element"


def parse(output: str) -> list[Proposal]:
    """Return what ``output`` proposes, in the order it proposes it."""
    visible = _THINKING.sub(_blank, output)
    found: list[tuple[int, Proposal]] = []

    for match in _ELEMENT.finditer(visible):
        found.append((match.start(), _read(match)))

    for match in _STRAY.finditer(_ELEMENT.sub(_blank, visible)):
        fragment = visible[match.start() : match.start() + _FRAGMENT_LENGTH]
        found.append((match.start(), Unparsed(fragment, MALFORMED)))

    return [proposal for _, proposal in sorted(found, key=lambda item: item[0])]


def _blank(match: re.Match[str]) -> str:
    # Keep every offset where it was, so that fragments are reported from the original output.
    return " " * len(match.group())


def _read(match: re.Match[str]) -> Proposal:
    tag = match["tag"]
    attributes = dict(_ATTRIBUTE.findall(match["attributes"]))
    content = (match["content"] or "").strip()
    fragment = match.group()[:_FRAGMENT_LENGTH]

    if tag == "note":
        return _read_note(content, attributes, fragment)

    if tag in _NEEDS_ATTRIBUTE and _NEEDS_ATTRIBUTE[tag] not in attributes:
        return Unparsed(fragment, MISSING_ATTRIBUTE)

    if tag in _NEEDS_CONTENT and not content:
        return Unparsed(fragment, EMPTY)

    if tag == "question":
        return NewQuestion(content, attributes.get("parent"))

    if tag == "close":
        return Close(attributes["question"], tuple(attributes.get("claims", "").split()))

    if tag == "retract":
        return Retract(attributes["claim"], content)

    if tag == "hypothesis":
        return Guess(content)

    if tag == "dead_end":
        return DeadEnd(attributes["question"], content)

    if tag == "search":
        return Search(content, attributes.get("question"))

    if tag == "open":
        return Open(content)

    return Answer(content, tuple(attributes.get("cites", "").split()))


def _read_note(content: str, attributes: dict[str, str], fragment: str) -> Proposal:
    quotes = tuple(Quote(match["quote"].strip(), Polarity(match["polarity"])) for match in _QUOTE.finditer(content))
    text = " ".join(_QUOTE.sub(" ", content).split())

    if not text and "claim" not in attributes:
        return Unparsed(fragment, EMPTY)

    return Note(text, quotes, attributes.get("question"), attributes.get("claim"), attributes.get("as"))


_NEEDS_ATTRIBUTE = {"close": "question", "retract": "claim", "dead_end": "question"}
_NEEDS_CONTENT = frozenset({"question", "retract", "hypothesis", "dead_end", "search", "open", "answer"})

"""Reading the elements of `tags@2` out of a model's output, in the order they were written."""

from __future__ import annotations

import re
from collections.abc import Callable

from ..contract import Polarity
from .proposals import (
    Answer,
    Close,
    DeadEnd,
    Guess,
    NewQuestion,
    Note,
    Open,
    Proposal,
    Quote,
    Retract,
    Search,
    Unparsed,
)

PARSER = "tags@2"

_TAGS = "note|question|close|retract|hypothesis|dead_end|search|open|answer"
# Thinking runs to where it is closed, or to the end of an output that was cut off before that.
_THINKING = re.compile(r"<think>.*?(?:</think\s*>|\Z)", re.DOTALL)
_ELEMENT = re.compile(
    rf"<(?P<tag>{_TAGS})(?P<attributes>(?:\s+\w+=\"[^\"]*\")*)\s*(?:/>|>(?P<content>.*?)</(?P=tag)\s*>)",
    re.DOTALL,
)
_ATTRIBUTE = re.compile(r"(\w+)=\"([^\"]*)\"")
_QUOTE = re.compile(r"<(?P<polarity>support|refute)>(?P<quote>.*?)</(?P=polarity)\s*>", re.DOTALL)
_STRAY = re.compile(rf"</?(?:{_TAGS}|support|refute)\b[^>]*>?")
_FRAGMENT_LENGTH = 80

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

    return _BUILD[tag](content, attributes)


def _read_note(content: str, attributes: dict[str, str], fragment: str) -> Proposal:
    quotes = tuple(Quote(match["quote"].strip(), Polarity(match["polarity"])) for match in _QUOTE.finditer(content))
    text = " ".join(_QUOTE.sub(" ", content).split())

    if not text and "claim" not in attributes:
        return Unparsed(fragment, EMPTY)

    return Note(text, quotes, attributes.get("question"), attributes.get("claim"), attributes.get("as"))


_NEEDS_ATTRIBUTE = {"close": "question", "retract": "claim", "dead_end": "question"}
_NEEDS_CONTENT = frozenset({"question", "retract", "hypothesis", "dead_end", "search", "open", "answer"})

# What an element other than a note becomes, from its content and its attributes.
_BUILD: dict[str, Callable[[str, dict[str, str]], Proposal]] = {
    "question": lambda content, attributes: NewQuestion(content, attributes.get("parent")),
    "close": lambda content, attributes: Close(attributes["question"], tuple(attributes.get("claims", "").split())),
    "retract": lambda content, attributes: Retract(attributes["claim"], content),
    "hypothesis": lambda content, attributes: Guess(content),
    "dead_end": lambda content, attributes: DeadEnd(attributes["question"], content),
    "search": lambda content, attributes: Search(content, attributes.get("question")),
    "open": lambda content, attributes: Open(content),
    "answer": lambda content, attributes: Answer(content, tuple(attributes.get("cites", "").split())),
}

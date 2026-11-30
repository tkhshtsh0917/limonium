"""The parser `tags@2`: from a model's output to the proposals it contains.

The output is free text with elements in angle brackets. Text outside elements is the model thinking
aloud and is ignored, and so is everything inside ``<think>``. Thinking that is never closed runs to
the end: an output that was cut off in the middle of it proposes nothing. What looks like an element
but cannot be read is reported, not guessed at.

The format belongs to this parser and its version, not to the contract.
"""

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
from .reader import EMPTY, MALFORMED, MISSING_ATTRIBUTE, PARSER, parse
from .thinking import outside_thinking

__all__ = [
    "Answer",
    "Close",
    "DeadEnd",
    "EMPTY",
    "Guess",
    "MALFORMED",
    "MISSING_ATTRIBUTE",
    "NewQuestion",
    "Note",
    "Open",
    "PARSER",
    "Proposal",
    "Quote",
    "Retract",
    "Search",
    "Unparsed",
    "outside_thinking",
    "parse",
]

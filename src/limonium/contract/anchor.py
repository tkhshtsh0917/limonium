"""Anchoring a quote: finding where in the stored text a quote occurs.

A model states a quote, never a position. The quote is searched in the texts of the task, first byte
for byte and then after normalizing both sides, and the place found is returned as a byte span. A
quote that occurs nowhere is rejected: there is no approximate matching.

The search is part of the contract. Two implementations must find the same candidates in the same
order, so the rules below are exact:

- An exact candidate is every byte offset at which the quote, without white space at its ends, occurs.
- A normalized candidate is found on a folded view of the text. The text is cut into units, each a
  character with the characters that combine with it; every unit is folded on its own; runs of white
  space become one space. A candidate is an occurrence of the normalized quote that starts at the
  beginning of a unit and ends at the end of one, so the text it covers normalizes to the normalized
  quote. Folding unit by unit can differ from folding a stretch as a whole when a character without
  a combining class decomposes into combining marks; such a stretch is not found.
- Candidates are ordered by the given order of the texts and then by position. Exact candidates, if
  there are any, are the only candidates.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import TypeVar

from .ids import Span
from .normalize import WHITE_SPACE, fold_v1, norm_v1
from .vocabulary import Match

_Searchable = TypeVar("_Searchable", str, bytes)


class QuoteRejection(StrEnum):
    """Why a quote was not anchored."""

    TOO_SHORT = "quote_too_short"
    TOO_LONG = "quote_too_long"
    NOT_FOUND = "quote_not_found"


class QuoteRejected(ValueError):
    """A quote could not be anchored. `reason` says why."""

    def __init__(self, reason: QuoteRejection, message: str) -> None:
        super().__init__(f"{reason.value}: {message}")
        self.reason = reason


@dataclass(frozen=True, slots=True)
class QuoteLimits:
    """The length a quote may have, in characters of its normalized form.

    A quote that is too short occurs in many places and says nothing about its source.
    """

    min_characters: int = 12
    max_characters: int = 400


DEFAULT_QUOTE_LIMITS = QuoteLimits()


@dataclass(frozen=True, slots=True)
class Anchor:
    """Where a quote was found: the first candidate, how it matched, and how many candidates there were."""

    span: Span
    match: Match
    n_candidates: int


@dataclass(frozen=True, slots=True)
class _Text:
    blob: str
    data: bytes
    characters: str

    def byte_offset(self, character_offset: int) -> int:
        return len(self.characters[:character_offset].encode("utf-8"))


@dataclass(frozen=True, slots=True)
class _FoldedView:
    """The folded characters of a text, each with the range of original characters it stands for."""

    characters: str
    origin_start: tuple[int, ...]
    origin_end: tuple[int, ...]
    starts_unit: tuple[bool, ...]
    ends_unit: tuple[bool, ...]


def anchor_quote(
    quote: str,
    texts: Sequence[tuple[str, bytes]],
    limits: QuoteLimits = DEFAULT_QUOTE_LIMITS,
) -> Anchor:
    """Find ``quote`` in ``texts``, given as pairs of a text blob's identifier and its bytes.

    The texts are searched in the given order, so the caller decides which text a quote most likely
    comes from by putting it first.

    Raises:
        QuoteRejected: if the quote is shorter or longer than ``limits`` allow, or occurs in no text.
        ValueError: if a text is not valid UTF-8.
    """
    pattern = norm_v1(quote)

    if len(pattern) < limits.min_characters:
        raise QuoteRejected(QuoteRejection.TOO_SHORT, f"a quote needs at least {limits.min_characters} characters")

    if len(pattern) > limits.max_characters:
        raise QuoteRejected(QuoteRejection.TOO_LONG, f"a quote may have at most {limits.max_characters} characters")

    decoded = [_Text(blob, data, data.decode("utf-8")) for blob, data in texts]
    exact = _exact_candidates(quote.strip(WHITE_SPACE), decoded)

    if exact:
        return Anchor(exact[0], Match.EXACT, len(exact))

    normalized = _normalized_candidates(pattern, decoded)

    if normalized:
        return Anchor(normalized[0], Match.NORMALIZED, len(normalized))

    raise QuoteRejected(QuoteRejection.NOT_FOUND, f"the quote occurs in none of the {len(decoded)} texts")


def _exact_candidates(quote: str, texts: Sequence[_Text]) -> list[Span]:
    # A lone surrogate has no place in UTF-8 text; encoded this way it simply matches nothing.
    needle = quote.encode("utf-8", "surrogatepass")

    return [Span(text.blob, start, start + len(needle)) for text in texts for start in _occurrences(text.data, needle)]


def _normalized_candidates(pattern: str, texts: Sequence[_Text]) -> list[Span]:
    spans = []

    for text in texts:
        view = _folded_view(text.characters)

        for start in _occurrences(view.characters, pattern):
            last = start + len(pattern) - 1

            # A candidate that cut a unit in two would cover more, or less, than the quote says.
            if not (view.starts_unit[start] and view.ends_unit[last]):
                continue

            first_character, end_character = view.origin_start[start], view.origin_end[last]

            spans.append(Span(text.blob, text.byte_offset(first_character), text.byte_offset(end_character)))

    return spans


def _occurrences(haystack: _Searchable, needle: _Searchable) -> Iterator[int]:
    """Yield every offset at which ``needle`` occurs in ``haystack``, overlapping ones included."""
    start = haystack.find(needle)

    while start != -1:
        yield start
        start = haystack.find(needle, start + 1)


def _folded_view(text: str) -> _FoldedView:
    characters: list[str] = []
    origin_start: list[int] = []
    origin_end: list[int] = []
    starts_unit: list[bool] = []
    ends_unit: list[bool] = []

    for unit_start, unit_end in _units(text):
        folded = fold_v1(text[unit_start:unit_end])

        for position, character in enumerate(folded):
            ends = position == len(folded) - 1

            if character in WHITE_SPACE:
                # A quote neither starts nor ends with a space, so where a run of white space came
                # from never decides a span; the run only has to become one space.
                if characters and characters[-1] == " ":
                    continue

                character = " "

            characters.append(character)
            origin_start.append(unit_start)
            origin_end.append(unit_end)
            starts_unit.append(position == 0)
            ends_unit.append(ends)

    return _FoldedView(
        "".join(characters), tuple(origin_start), tuple(origin_end), tuple(starts_unit), tuple(ends_unit)
    )


def _units(text: str) -> Iterator[tuple[int, int]]:
    """Cut ``text`` into ranges of characters that fold independently of their neighbours."""
    start = 0

    for index in range(1, len(text)):
        if _starts_unit(text, start, index):
            yield start, index
            start = index

    if text:
        yield start, len(text)


def _starts_unit(text: str, unit_start: int, index: int) -> bool:
    character = text[index]

    # An ASCII character combines with nothing before it.
    if character.isascii():
        return True

    if unicodedata.combining(character):
        return False

    # A character without a combining class can still merge with what precedes it, as a Hangul vowel
    # or a half-width voiced sound mark does.
    unit = text[unit_start:index]

    return fold_v1(unit + character) == fold_v1(unit) + fold_v1(character)

"""The folded view of a text: its normalized form, cut into units that map back to bytes of the original."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass

from ..normalize import WHITE_SPACE, fold_v1


@dataclass(frozen=True, slots=True)
class Text:
    """A text to search in: the blob it is stored as, its bytes and its characters."""

    blob: str
    data: bytes
    characters: str

    def byte_offset(self, character_offset: int) -> int:
        """Return the position in bytes of the character at ``character_offset``."""
        return len(self.characters[:character_offset].encode("utf-8"))


@dataclass(frozen=True, slots=True)
class FoldedView:
    """The folded characters of a text, each with the range of original characters it stands for."""

    characters: str
    origin_start: tuple[int, ...]
    origin_end: tuple[int, ...]
    starts_unit: tuple[bool, ...]
    ends_unit: tuple[bool, ...]


def folded_view(text: str) -> FoldedView:
    """Return ``text`` folded for comparison, with the place in the original that each folded character stands for."""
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

    return FoldedView("".join(characters), tuple(origin_start), tuple(origin_end), tuple(starts_unit), tuple(ends_unit))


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

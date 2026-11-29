"""Showing part of long documents: the passages around the words that were searched for."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from itertools import islice, zip_longest

from ..ports import TokenCounter

# Characters shown at least on each side of a found word, and the most passages taken. Provisional.
_REACH = 240
_MOST_PASSAGES = 32
_GAP = "[...]"

_Passage = tuple[int, int]


def shares(sizes: Sequence[int], allowance: int) -> list[int]:
    """Share ``allowance`` tokens among documents of ``sizes`` tokens, and return the share of each.

    The shares are equal, except that a document that needs less than its share leaves the rest to
    the others.
    """
    allotted = [0] * len(sizes)
    left = allowance

    for served, index in enumerate(sorted(range(len(sizes)), key=lambda index: sizes[index])):
        allotted[index] = min(sizes[index], left // (len(sizes) - served))
        left -= allotted[index]

    return allotted


def excerpt(text: str, terms: Sequence[str], allowance: int, counter: TokenCounter) -> str:
    """Return ``text`` if it fits ``allowance`` tokens, and otherwise the passages around ``terms`` that do.

    A passage is taken for every term in turn, the rarest term first, unless the excerpt would no
    longer fit. The passages are then widened for as long as it still fits. They appear in the
    order of the text, with a mark where text is left out. When no term occurs, or not even one
    passage fits, the beginning of the text is shown.
    """
    if counter.count(text) <= allowance:
        return text

    def fits(places: Sequence[int], reach: int) -> bool:
        return counter.count(_shown(text, _passages(places, reach))) <= allowance

    taken: list[int] = []

    for place in islice(_places(text, terms), _MOST_PASSAGES):
        if fits([*taken, place], _REACH):
            taken.append(place)

    if not taken:
        return _beginning(text, allowance, counter)

    reach = _REACH

    # Doubling ends: passages that reach over the whole text are the text, which does not fit.
    while fits(taken, 2 * reach):
        reach *= 2

    return _shown(text, _passages(taken, reach))


def _places(text: str, terms: Sequence[str]) -> Iterator[int]:
    """Yield where the terms occur: the first place of each term, then the second of each, and so on."""
    words = [term for term in dict.fromkeys(terms) if term]
    found = [[match.start() for match in re.finditer(re.escape(word), text, re.IGNORECASE)] for word in words]
    rarest_first = sorted((places for places in found if places), key=len)

    for turn in zip_longest(*rarest_first):
        yield from (place for place in turn if place is not None)


def _passages(places: Sequence[int], reach: int) -> list[_Passage]:
    """Return the stretches within ``reach`` characters of ``places``, joined where they meet.

    A stretch may end beyond the text: it then runs to the end of it.
    """
    passages: list[_Passage] = []

    for place in sorted(places):
        start, end = max(place - reach, 0), place + reach

        if passages and start <= passages[-1][1]:
            passages[-1] = (passages[-1][0], end)
        else:
            passages.append((start, end))

    return passages


def _shown(text: str, passages: Sequence[_Passage]) -> str:
    parts = [text[start:end] for start, end in passages]
    before = [_GAP] if passages[0][0] > 0 else []
    after = [_GAP] if passages[-1][1] < len(text) else []

    return " ".join([*before, f" {_GAP} ".join(parts), *after])


def _beginning(text: str, allowance: int, counter: TokenCounter) -> str:
    """Return the longest beginning of ``text`` that fits, marked as cut."""
    low, high = 0, len(text)

    while low < high:
        middle = (low + high + 1) // 2

        if counter.count(f"{text[:middle]} {_GAP}") <= allowance:
            low = middle
        else:
            high = middle - 1

    return f"{text[:low]} {_GAP}"

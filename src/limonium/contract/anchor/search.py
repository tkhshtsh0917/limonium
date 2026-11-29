"""Finding a quote in the stored texts: byte for byte first, then after normalizing both sides."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import TypeVar

from ..ids import Span
from ..normalize import WHITE_SPACE, norm_v1
from ..vocabulary import Match
from .folded import _folded_view, _Text
from .quote import DEFAULT_QUOTE_LIMITS, Anchor, QuoteLimits, QuoteRejected, QuoteRejection

_Searchable = TypeVar("_Searchable", str, bytes)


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

"""Anchoring: what holds for any text and any quote taken from it."""

from __future__ import annotations

from collections.abc import Callable

from hypothesis import given
from hypothesis import strategies as st

from limonium.contract import WHITE_SPACE, Match, QuoteLimits, QuoteRejected, anchor_quote, blob_id, norm_v1

ANY_LENGTH = QuoteLimits(min_characters=1, max_characters=10_000)

# Characters that normalization treats in different ways: plain, cased, wide, composed and decomposed,
# expanding, conjoining, and several kinds of white space.
CHARACTERS = st.sampled_from(
    list("abAB19 \n\t　 ")
    + ["Ａ", "ａ", "ｶ", "ﾞ", "ﾃ", "ｰ", "が", "か", "゙", "ガ"]
    + ["É", "e", "́", "ß", "ﬁ", "한", "ᄒ", "ᅡ", "ᆫ", "年", "。"],
)
TEXTS = st.text(CHARACTERS, min_size=1, max_size=40)
RECASTS: st.SearchStrategy[Callable[[str], str]] = st.sampled_from([str, str.upper, str.lower, str.casefold, norm_v1])


@st.composite
def texts_and_quotes(draw: st.DrawFn) -> tuple[str, str]:
    """A text and a quote taken from it, sometimes rewritten the way a model rewrites what it copies."""
    text = draw(TEXTS)
    start = draw(st.integers(0, len(text) - 1))
    end = draw(st.integers(start + 1, len(text)))

    return text, draw(RECASTS)(text[start:end])


@given(texts_and_quotes())
def test_an_anchored_span_covers_text_that_normalizes_to_the_quote(sample: tuple[str, str]) -> None:
    text, quote = sample
    data = text.encode("utf-8")

    try:
        anchor = anchor_quote(quote, [(blob_id(data), data)], ANY_LENGTH)
    except QuoteRejected:
        return

    covered = data[anchor.span.start : anchor.span.end].decode("utf-8")

    assert norm_v1(covered) == norm_v1(quote)
    assert covered == covered.strip(WHITE_SPACE)
    assert anchor.n_candidates >= 1

    if anchor.match is Match.EXACT:
        assert covered == quote.strip(WHITE_SPACE)


@given(TEXTS, st.data())
def test_a_stretch_of_the_text_itself_is_anchored_exactly(text: str, data: st.DataObject) -> None:
    start = data.draw(st.integers(0, len(text) - 1))
    end = data.draw(st.integers(start + 1, len(text)))
    quote = text[start:end]
    encoded = text.encode("utf-8")

    if not norm_v1(quote):
        return

    anchor = anchor_quote(quote, [(blob_id(encoded), encoded)], ANY_LENGTH)

    assert anchor.match is Match.EXACT
    assert anchor.span.start == encoded.find(quote.strip(WHITE_SPACE).encode("utf-8"))

"""Anchoring: the stored vectors hold, and a span that is returned covers text that says what the quote says."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from limonium.contract import (
    WHITE_SPACE,
    Match,
    QuoteLimits,
    QuoteRejected,
    QuoteRejection,
    Span,
    anchor_quote,
    blob_id,
    norm_v1,
)

VECTORS: dict[str, Any] = json.loads(
    (Path(__file__).parents[2] / "conformance" / "v0" / "anchoring.json").read_text(encoding="utf-8"),
)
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


@pytest.mark.parametrize("case", VECTORS["cases"], ids=[case["name"] for case in VECTORS["cases"]])
def test_a_quote_is_anchored_as_the_stored_vector_says(case: dict[str, Any]) -> None:
    limits = QuoteLimits(**VECTORS["limits"])
    pairs = [(blob_id(text.encode("utf-8")), text.encode("utf-8")) for text in case["texts"]]
    expect = case["expect"]

    if "rejected" in expect:
        with pytest.raises(QuoteRejected) as error:
            anchor_quote(case["quote"], pairs, limits)

        assert error.value.reason.value == expect["rejected"]
        return

    anchor = anchor_quote(case["quote"], pairs, limits)
    blob, data = pairs[expect["text"]]
    covers = expect["covers"].encode("utf-8")
    start = occurrence(data, covers, expect["occurrence"])

    assert anchor.span == Span(blob, start, start + len(covers))
    assert anchor.match.value == expect["match"]
    assert anchor.n_candidates == expect["n_candidates"]


def occurrence(data: bytes, needle: bytes, index: int) -> int:
    """The byte offset of the ``index``-th occurrence of ``needle``, found without the code under test."""
    start = data.index(needle)

    for _ in range(index):
        start = data.index(needle, start + 1)

    return start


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


def test_a_quote_with_a_lone_surrogate_is_not_found() -> None:
    data = b"The company was founded by X in 1999."

    with pytest.raises(QuoteRejected) as error:
        anchor_quote("founded by X in \ud800 1999", [(blob_id(data), data)])

    assert error.value.reason is QuoteRejection.NOT_FOUND


def test_a_text_that_is_not_utf8_is_an_error_of_the_caller() -> None:
    data = b"founded by X in 1999 \xff"

    with pytest.raises(ValueError):
        anchor_quote("founded by X in 1999", [(blob_id(data), data)])


def test_without_any_text_a_quote_is_not_found() -> None:
    with pytest.raises(QuoteRejected) as error:
        anchor_quote("founded by X in 1999", [])

    assert error.value.reason is QuoteRejection.NOT_FOUND

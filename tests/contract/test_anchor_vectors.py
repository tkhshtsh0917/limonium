"""Anchoring: quotes are anchored as the stored vectors say."""

from __future__ import annotations

import json
from typing import Any

import pytest
from golden import CONFORMANCE

from limonium.contract import QuoteLimits, QuoteRejected, Span, anchor_quote, blob_id

VECTORS: dict[str, Any] = json.loads((CONFORMANCE / "anchoring.json").read_text(encoding="utf-8"))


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

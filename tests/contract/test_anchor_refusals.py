"""Anchoring: quotes that are not found, and texts that are an error of the caller."""

from __future__ import annotations

import pytest

from limonium.contract import QuoteRejected, QuoteRejection, anchor_quote, blob_id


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

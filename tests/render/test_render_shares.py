"""Shares: how the room for documents is divided among them."""

from __future__ import annotations

from limonium.render.excerpt import shares


def test_documents_that_all_need_more_get_equal_shares() -> None:
    assert shares([100, 100], 60) == [30, 30]


def test_a_document_that_needs_less_than_its_share_leaves_the_rest_to_the_others() -> None:
    assert shares([10, 100], 60) == [10, 50]
    assert shares([100, 10], 60) == [50, 10]
    assert shares([5, 100, 30], 90) == [5, 55, 30]


def test_documents_that_fit_get_what_they_need() -> None:
    assert shares([10, 20], 60) == [10, 20]


def test_what_cannot_be_shared_equally_goes_to_the_later_documents() -> None:
    assert shares([100, 100, 100], 100) == [33, 33, 34]


def test_no_documents_get_no_shares() -> None:
    assert shares([], 60) == []

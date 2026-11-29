"""Normalization: what is folded, what is left alone, and stability under a second application."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from limonium.contract import norm_v1


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ＡＢＣ１２３", "abc123"),
        ("ｶﾞｲﾄﾞ", "ガイド"),
        ("Straße", "strasse"),
        ("ﬁne", "fine"),
        ("  a \t\n b　c d e  ", "a b c d e"),
        ("①", "1"),
        ("", ""),
        (" 　\n", ""),
    ],
    ids=[
        "full-width letters and digits",
        "half-width katakana with a voiced mark",
        "sharp s",
        "ligature",
        "runs of white space of several kinds",
        "circled digit",
        "empty",
        "white space only",
    ],
)
def test_compatibility_forms_case_and_white_space_are_folded(text: str, expected: str) -> None:
    assert norm_v1(text) == expected


@pytest.mark.parametrize(
    "text",
    ["東京都", "とうきょう", "2026年11月29日", "a-b", "a_b", "résumé"],
)
def test_text_already_in_normal_form_is_left_alone(text: str) -> None:
    assert norm_v1(text) == text


def test_spelling_variants_are_not_merged() -> None:
    assert norm_v1("サーバー") != norm_v1("サーバ")
    assert norm_v1("colour") != norm_v1("color")


def test_kana_types_are_not_merged() -> None:
    assert norm_v1("とうきょう") != norm_v1("トウキョウ")


@given(st.text())
def test_a_second_application_changes_nothing(text: str) -> None:
    once = norm_v1(text)

    assert norm_v1(once) == once


@given(st.text())
def test_the_result_has_no_white_space_at_the_ends_and_no_runs(text: str) -> None:
    normalized = norm_v1(text)

    assert normalized == normalized.strip(" ")
    assert "  " not in normalized

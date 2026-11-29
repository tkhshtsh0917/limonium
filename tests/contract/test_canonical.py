"""Canonical JSON against RFC 8785 examples and against the standard library as an independent oracle."""

from __future__ import annotations

import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from limonium.contract import MAX_SAFE_INTEGER, CanonicalEncodingError, canonical_bytes

# Text without surrogates: every such string is valid UTF-8.
unicode_text = st.text(alphabet=st.characters(exclude_categories=["Cs"]))

canonical_values = st.recursive(
    st.none() | st.booleans() | st.integers(-MAX_SAFE_INTEGER, MAX_SAFE_INTEGER) | unicode_text,
    lambda children: st.lists(children) | st.dictionaries(unicode_text, children),
    max_leaves=20,
)


def test_members_are_ordered_by_utf16_code_units_as_in_rfc_8785() -> None:
    value = {
        "€": "Euro Sign",
        "\r": "Carriage Return",
        "דּ": "Hebrew Letter Dalet With Dagesh",
        "1": "One",
        "\U0001f600": "Emoji: Grinning Face",
        "\u0080": "Control",
        "ö": "Latin Small Letter O With Diaeresis",
    }

    ordered = list(json.loads(canonical_bytes(value)).values())

    assert ordered == [
        "Carriage Return",
        "One",
        "Control",
        "Latin Small Letter O With Diaeresis",
        "Euro Sign",
        "Emoji: Grinning Face",
        "Hebrew Letter Dalet With Dagesh",
    ]


def test_literals_and_integers_have_their_shortest_form() -> None:
    assert canonical_bytes([None, True, False, 0, -1, MAX_SAFE_INTEGER]) == b"[null,true,false,0,-1,9007199254740991]"


def test_a_boolean_is_not_encoded_as_an_integer() -> None:
    assert canonical_bytes(True) != canonical_bytes(1)


def test_there_is_no_insignificant_whitespace() -> None:
    assert canonical_bytes({"b": [1, 2], "a": {"c": "d"}}) == b'{"a":{"c":"d"},"b":[1,2]}'


def test_only_quotes_backslashes_and_control_characters_are_escaped() -> None:
    text = '"\\/\b\f\n\r\t\u0000\u001f\u007f éあ\U0001f600'

    encoded = canonical_bytes(text).decode("utf-8")

    assert encoded == '"\\"\\\\/\\b\\f\\n\\r\\t\\u0000\\u001f\u007f éあ\U0001f600"'


def test_a_tuple_and_a_list_encode_the_same() -> None:
    assert canonical_bytes((1, "a")) == canonical_bytes([1, "a"])


@pytest.mark.parametrize(
    "value",
    [
        1.0,
        float("nan"),
        MAX_SAFE_INTEGER + 1,
        -MAX_SAFE_INTEGER - 1,
        {1: "a"},
        "\ud800",
        {"\udfff": 1},
        b"bytes",
        {"a", "b"},
        object(),
    ],
    ids=[
        "float",
        "nan",
        "integer above the safe range",
        "integer below the safe range",
        "key that is not a string",
        "lone surrogate in a string",
        "lone surrogate in a key",
        "bytes",
        "set",
        "arbitrary object",
    ],
)
def test_values_outside_the_contract_are_rejected(value: object) -> None:
    with pytest.raises(CanonicalEncodingError):
        canonical_bytes(value)  # type: ignore[arg-type]


def test_the_error_names_the_path_to_the_offending_value() -> None:
    with pytest.raises(CanonicalEncodingError, match=r"\$\.outer\[1\]\.inner"):
        canonical_bytes({"outer": [0, {"inner": 0.5}]})  # type: ignore[dict-item]


@given(unicode_text)
def test_strings_match_the_standard_library_without_ascii_escaping(text: str) -> None:
    assert canonical_bytes(text) == json.dumps(text, ensure_ascii=False).encode("utf-8")


@given(canonical_values)
def test_decoding_the_canonical_form_gives_the_value_back(value: object) -> None:
    assert json.loads(canonical_bytes(value)) == value  # type: ignore[arg-type]


@given(st.dictionaries(unicode_text, st.integers(-5, 5), min_size=2))
def test_the_encoding_does_not_depend_on_insertion_order(value: dict[str, int]) -> None:
    reversed_order = dict(reversed(list(value.items())))

    assert canonical_bytes(reversed_order) == canonical_bytes(value)

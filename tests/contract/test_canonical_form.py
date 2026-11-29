"""Canonical JSON: the one form of a value."""

from __future__ import annotations

import json

from limonium.contract import MAX_SAFE_INTEGER, canonical_bytes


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

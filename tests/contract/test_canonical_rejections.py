"""Canonical JSON: values outside the contract are rejected."""

from __future__ import annotations

import pytest

from limonium.contract import MAX_SAFE_INTEGER, CanonicalEncodingError, canonical_bytes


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

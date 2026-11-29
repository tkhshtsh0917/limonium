"""Canonical JSON: what holds for every value."""

from __future__ import annotations

import json

from hypothesis import given
from hypothesis import strategies as st

from limonium.contract import MAX_SAFE_INTEGER, canonical_bytes

# Text without surrogates: every such string is valid UTF-8.
unicode_text = st.text(alphabet=st.characters(exclude_categories=["Cs"]))

canonical_values = st.recursive(
    st.none() | st.booleans() | st.integers(-MAX_SAFE_INTEGER, MAX_SAFE_INTEGER) | unicode_text,
    lambda children: st.lists(children) | st.dictionaries(unicode_text, children),
    max_leaves=20,
)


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

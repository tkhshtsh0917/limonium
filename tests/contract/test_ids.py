"""Identifiers: known answers computed by hand, equivalence under normalization, separation by kind."""

from __future__ import annotations

import hashlib

import pytest

from limonium.contract import (
    Span,
    blob_id,
    hypothesis_id,
    is_digest,
    keyed_claim_id,
    query_id,
    question_id,
    span_id,
    text_claim_id,
)

EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
BLOB = "a" * 64


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_a_blob_is_identified_by_the_sha256_of_its_bytes() -> None:
    assert blob_id(b"") == EMPTY_SHA256


def test_identifiers_are_digests_of_the_canonical_identity() -> None:
    assert question_id("t1", "abc") == sha256('{"kind":"question","task":"t1","text":"abc"}')
    assert query_id("search", "abc") == sha256('{"kind":"query","text":"abc","tool":"search"}')
    assert text_claim_id("t1", "abc") == sha256('{"kind":"claim","task":"t1","text":"abc"}')
    assert hypothesis_id("t1", "abc") == sha256('{"kind":"hypothesis","task":"t1","text":"abc"}')
    assert span_id(Span(BLOB, 3, 9)) == sha256(f'{{"end":9,"kind":"span","start":3,"text_blob":"{BLOB}"}}')
    assert keyed_claim_id("t1", {"entity": "x", "attribute": "y"}) == sha256(
        '{"key":{"attribute":"y","entity":"x"},"kind":"claim","task":"t1"}',
    )


def test_text_that_differs_only_in_form_gets_the_same_identifier() -> None:
    assert question_id("t1", "ＴＯＫＹＯ　の人口") == question_id("t1", "tokyo の人口")
    assert query_id("search", "  Population\tof Tokyo ") == query_id("search", "population of tokyo")
    assert text_claim_id("t1", "Ａ is Ｂ") == text_claim_id("t1", "a is b")


def test_the_same_text_in_different_kinds_does_not_collide() -> None:
    identifiers = {
        question_id("t1", "abc"),
        text_claim_id("t1", "abc"),
        hypothesis_id("t1", "abc"),
        query_id("t1", "abc"),
    }

    assert len(identifiers) == 4


def test_questions_claims_and_hypotheses_are_scoped_to_their_task() -> None:
    assert question_id("t1", "abc") != question_id("t2", "abc")
    assert text_claim_id("t1", "abc") != text_claim_id("t2", "abc")
    assert keyed_claim_id("t1", ["x", "y"]) != keyed_claim_id("t2", ["x", "y"])
    assert hypothesis_id("t1", "abc") != hypothesis_id("t2", "abc")


def test_a_keyed_claim_does_not_depend_on_the_order_of_the_key_members() -> None:
    assert keyed_claim_id("t1", {"a": 1, "b": 2}) == keyed_claim_id("t1", {"b": 2, "a": 1})


def test_a_key_is_not_normalized_as_text() -> None:
    assert keyed_claim_id("t1", "ABC") != keyed_claim_id("t1", "abc")


@pytest.mark.parametrize(
    ("text_blob", "start", "end"),
    [
        ("not-a-digest", 0, 1),
        ("A" * 64, 0, 1),
        (BLOB, 5, 5),
        (BLOB, 6, 5),
        (BLOB, -1, 5),
    ],
    ids=["not a digest", "uppercase digest", "empty range", "reversed range", "negative start"],
)
def test_a_span_with_a_malformed_blob_or_range_is_rejected(text_blob: str, start: int, end: int) -> None:
    with pytest.raises(ValueError):
        Span(text_blob, start, end)


def test_a_digest_is_64_lowercase_hexadecimal_characters() -> None:
    assert is_digest(EMPTY_SHA256)
    assert not is_digest(EMPTY_SHA256.upper())
    assert not is_digest(EMPTY_SHA256[:-1])
    assert not is_digest(EMPTY_SHA256 + "0")
    assert not is_digest(EMPTY_SHA256 + "\n")

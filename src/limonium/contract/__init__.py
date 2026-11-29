"""The contract: encoding, identifiers and derivation rules that do not depend on the implementation.

Everything here is a pure function over plain data. Two implementations of the contract must produce the
same bytes and the same identifiers for the same input.
"""

from .canonical import MAX_SAFE_INTEGER, CanonicalEncodingError, CanonicalValue, canonical_bytes
from .hashing import digest_of, is_digest, sha256_hex
from .ids import (
    Span,
    blob_id,
    hypothesis_id,
    keyed_claim_id,
    query_id,
    question_id,
    span_id,
    text_claim_id,
)
from .normalize import UNICODE_VERSION, norm_v1

CONTRACT_VERSION = 0

__all__ = [
    "CONTRACT_VERSION",
    "MAX_SAFE_INTEGER",
    "UNICODE_VERSION",
    "CanonicalEncodingError",
    "CanonicalValue",
    "Span",
    "blob_id",
    "canonical_bytes",
    "digest_of",
    "hypothesis_id",
    "is_digest",
    "keyed_claim_id",
    "norm_v1",
    "query_id",
    "question_id",
    "sha256_hex",
    "span_id",
    "text_claim_id",
]

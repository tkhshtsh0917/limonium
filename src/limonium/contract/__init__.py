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
from .ops import (
    MAX_SCORE,
    TIERS,
    Entry,
    Op,
    OpValidationError,
    actor_kind,
    decode_entry,
    encode_entry,
    entry_line,
    op_id,
    parse_entry_line,
)
from .version import CONTRACT_VERSION
from .vocabulary import ActorKind, Field, FieldKind, OpSpec, OpType, spec_of, vocabulary_document

__all__ = [
    "CONTRACT_VERSION",
    "MAX_SAFE_INTEGER",
    "MAX_SCORE",
    "TIERS",
    "UNICODE_VERSION",
    "ActorKind",
    "CanonicalEncodingError",
    "CanonicalValue",
    "Entry",
    "Field",
    "FieldKind",
    "Op",
    "OpSpec",
    "OpType",
    "OpValidationError",
    "Span",
    "actor_kind",
    "blob_id",
    "canonical_bytes",
    "decode_entry",
    "digest_of",
    "encode_entry",
    "entry_line",
    "hypothesis_id",
    "is_digest",
    "keyed_claim_id",
    "norm_v1",
    "op_id",
    "parse_entry_line",
    "query_id",
    "question_id",
    "sha256_hex",
    "span_id",
    "spec_of",
    "text_claim_id",
    "vocabulary_document",
]

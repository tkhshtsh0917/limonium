"""The contract: encoding, identifiers and derivation rules that do not depend on the implementation.

Everything here is a pure function over plain data. Two implementations of the contract must produce the
same bytes and the same identifiers for the same input.
"""

from .canonical import MAX_SAFE_INTEGER, CanonicalEncodingError, CanonicalValue, canonical_bytes
from .criteria import ANCHOR_TIER, JUDGE_TIERS, Criteria, criteria_from, criteria_value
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
from .vocabulary import (
    ActorKind,
    Field,
    FieldKind,
    OpSpec,
    OpType,
    Origin,
    Outcome,
    Polarity,
    Verdict,
    spec_of,
    vocabulary_document,
)

__all__ = [
    "ANCHOR_TIER",
    "CONTRACT_VERSION",
    "JUDGE_TIERS",
    "MAX_SAFE_INTEGER",
    "MAX_SCORE",
    "UNICODE_VERSION",
    "ActorKind",
    "CanonicalEncodingError",
    "CanonicalValue",
    "Criteria",
    "Entry",
    "Field",
    "FieldKind",
    "Op",
    "OpSpec",
    "OpType",
    "OpValidationError",
    "Origin",
    "Outcome",
    "Polarity",
    "Span",
    "Verdict",
    "actor_kind",
    "blob_id",
    "canonical_bytes",
    "criteria_from",
    "criteria_value",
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

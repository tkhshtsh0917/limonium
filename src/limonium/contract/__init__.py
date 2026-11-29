"""The contract: encoding, identifiers and derivation rules that do not depend on the implementation.

Everything here is a pure function over plain data. Two implementations of the contract must produce the
same bytes and the same identifiers for the same input.
"""

from .canonical import MAX_SAFE_INTEGER, CanonicalEncodingError, CanonicalValue, canonical_bytes
from .criteria import ANCHOR_TIER, JUDGE_TIERS, Criteria, criteria_from, criteria_value
from .derive import (
    ClaimStanding,
    ClaimStatus,
    QuestionStanding,
    QuestionStatus,
    citable_claims,
    claim_standings,
    live_site,
    question_standings,
)
from .fold import LogInvariantError, Violation, advance, begin, check, fold, has_fact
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
from .state import State, state_document, state_hash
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
    "ClaimStanding",
    "ClaimStatus",
    "Criteria",
    "Entry",
    "Field",
    "FieldKind",
    "LogInvariantError",
    "Op",
    "OpSpec",
    "OpType",
    "OpValidationError",
    "Origin",
    "Outcome",
    "Polarity",
    "QuestionStanding",
    "QuestionStatus",
    "Span",
    "State",
    "Verdict",
    "Violation",
    "actor_kind",
    "advance",
    "begin",
    "blob_id",
    "canonical_bytes",
    "check",
    "citable_claims",
    "claim_standings",
    "criteria_from",
    "criteria_value",
    "decode_entry",
    "digest_of",
    "encode_entry",
    "entry_line",
    "fold",
    "has_fact",
    "hypothesis_id",
    "is_digest",
    "keyed_claim_id",
    "live_site",
    "norm_v1",
    "op_id",
    "parse_entry_line",
    "query_id",
    "question_id",
    "question_standings",
    "sha256_hex",
    "span_id",
    "spec_of",
    "state_document",
    "state_hash",
    "text_claim_id",
    "vocabulary_document",
]

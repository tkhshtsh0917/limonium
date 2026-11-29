"""The vocabulary of ops: what may be recorded, with which fields, and by whom.

The vocabulary is a table, not code. `vocabulary_document` renders it as a canonical value, so an
implementation in another language can read the same table, and a stored copy of that document guards
the contract against accidental change.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from .canonical import CanonicalValue
from .version import CONTRACT_VERSION


class OpType(StrEnum):
    """What happened. Names are in the past tense: an op records a fact, it is not a command."""

    SOURCE_FETCHED = "SOURCE_FETCHED"
    TEXT_EXTRACTED = "TEXT_EXTRACTED"
    SOURCE_INVALIDATED = "SOURCE_INVALIDATED"

    QUESTION_OPENED = "QUESTION_OPENED"
    QUESTION_CLOSED = "QUESTION_CLOSED"
    QUERY_ISSUED = "QUERY_ISSUED"
    QUERY_RETURNED = "QUERY_RETURNED"
    DEAD_END_NOTED = "DEAD_END_NOTED"

    CLAIM_NOTED = "CLAIM_NOTED"
    LINK_ANCHORED = "LINK_ANCHORED"
    HYPOTHESIS_NOTED = "HYPOTHESIS_NOTED"
    CLAIM_RETRACTED = "CLAIM_RETRACTED"

    LINK_JUDGED = "LINK_JUDGED"
    CLAIMS_EQUATED = "CLAIMS_EQUATED"
    CLAIMS_DISTINGUISHED = "CLAIMS_DISTINGUISHED"
    EQUATION_REVOKED = "EQUATION_REVOKED"
    CONFLICT_RESOLVED = "CONFLICT_RESOLVED"

    TASK_OPENED = "TASK_OPENED"
    MODEL_CALLED = "MODEL_CALLED"
    VIEW_RENDERED = "VIEW_RENDERED"
    PROPOSAL_REJECTED = "PROPOSAL_REJECTED"
    STOP_REQUESTED = "STOP_REQUESTED"
    STOP_VETOED = "STOP_VETOED"
    ANSWER_COMMITTED = "ANSWER_COMMITTED"
    CHECKPOINTED = "CHECKPOINTED"
    TASK_SEALED = "TASK_SEALED"

    LEAD_IMPORTED = "LEAD_IMPORTED"


class ActorKind(StrEnum):
    """Where an op originates. The kernel commits every op; the actor says whose statement it is."""

    KERNEL = "kernel"
    USER = "user"
    POLICY = "policy"
    JUDGE = "judge"
    TOOL = "tool"


class Outcome(StrEnum):
    """How a question was closed."""

    ANSWERED = "answered"
    ABANDONED = "abandoned"
    MERGED = "merged"


class Polarity(StrEnum):
    """What a quote was proposed to do to a claim."""

    SUPPORT = "support"
    REFUTE = "refute"


class Match(StrEnum):
    """How a quote was found in a text: byte for byte, or after normalizing both."""

    EXACT = "exact"
    NORMALIZED = "normalized"


class Verdict(StrEnum):
    """What a judge found a span to do to a claim."""

    ENTAILS = "entails"
    CONTRADICTS = "contradicts"
    NEUTRAL = "neutral"


class Origin(StrEnum):
    """Where a hypothesis comes from."""

    PARAMETRIC = "parametric"
    LEAD = "lead"
    INFERENCE = "inference"


class FieldKind(StrEnum):
    """The shape a field's value must have."""

    DIGEST = "digest"
    TEXT = "text"
    COUNT = "count"
    SCORE = "score"
    TIER = "tier"
    SPAN = "span"
    DIGESTS = "digests"
    TEXTS = "texts"
    CHOICE = "choice"
    RESULTS = "results"
    VALUE = "value"


@dataclass(frozen=True, slots=True)
class Field:
    """One field of an op body. `choices` lists the allowed values of a choice field."""

    name: str
    kind: FieldKind
    required: bool = True
    choices: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class OpSpec:
    """The rules for one op type.

    `identity` names the fields that make two ops the same fact; recording the same fact twice leaves
    one op. `None` marks an event, which is identified by its position in the log and may repeat.
    `rules` names checks that involve more than one field.
    """

    type: OpType
    actors: frozenset[ActorKind]
    fields: tuple[Field, ...] = ()
    identity: tuple[str, ...] | None = None
    actor_in_identity: bool = False
    rules: tuple[str, ...] = ()


def _digest(name: str) -> Field:
    return Field(name, FieldKind.DIGEST)


def _text(name: str) -> Field:
    return Field(name, FieldKind.TEXT)


def _count(name: str) -> Field:
    return Field(name, FieldKind.COUNT)


def _digests(name: str) -> Field:
    return Field(name, FieldKind.DIGESTS)


def _value(name: str) -> Field:
    return Field(name, FieldKind.VALUE)


def _choice(name: str, *choices: str) -> Field:
    return Field(name, FieldKind.CHOICE, choices=choices)


def _optional(field: Field) -> Field:
    return replace(field, required=False)


def _by(*kinds: ActorKind) -> frozenset[ActorKind]:
    return frozenset(kinds)


_KERNEL = _by(ActorKind.KERNEL)
_POLICY = _by(ActorKind.POLICY)
_JUDGE = _by(ActorKind.JUDGE)
_SCORE = Field("score", FieldKind.SCORE)
_TIER = Field("tier", FieldKind.TIER)

_SPECS = (
    # Evidence
    OpSpec(
        OpType.SOURCE_FETCHED,
        actors=_by(ActorKind.TOOL),
        fields=(
            _text("url"),
            _text("site"),
            _digest("raw_blob"),
            _count("http_status"),
            _count("fetched_at"),
            _count("wall_ms"),
        ),
    ),
    OpSpec(
        OpType.TEXT_EXTRACTED,
        actors=_KERNEL,
        fields=(_digest("raw_blob"), _digest("text_blob"), _text("extractor")),
        identity=("raw_blob", "extractor"),
    ),
    OpSpec(
        OpType.SOURCE_INVALIDATED,
        actors=_KERNEL,
        fields=(_text("url"), _digest("old_raw_blob"), _digest("new_raw_blob")),
        rules=("new_blob_differs_from_old",),
    ),
    # Search
    OpSpec(
        OpType.QUESTION_OPENED,
        actors=_by(ActorKind.KERNEL, ActorKind.POLICY, ActorKind.USER),
        fields=(_digest("question_id"), _text("text"), _optional(_digest("parent"))),
        identity=("question_id",),
        rules=("question_id_matches_text",),
    ),
    OpSpec(
        OpType.QUESTION_CLOSED,
        actors=_POLICY,
        fields=(
            _digest("question_id"),
            _choice("outcome", *Outcome),
            _optional(_digests("by_claims")),
        ),
        rules=("by_claims_only_when_answered",),
    ),
    OpSpec(
        OpType.QUERY_ISSUED,
        actors=_POLICY,
        fields=(_digest("query_id"), _text("text"), _text("tool"), _optional(_digest("for_question"))),
        rules=("query_id_matches_text",),
    ),
    OpSpec(
        OpType.QUERY_RETURNED,
        actors=_KERNEL,
        fields=(_digest("query_id"), Field("results", FieldKind.RESULTS), _count("wall_ms")),
    ),
    OpSpec(
        OpType.DEAD_END_NOTED,
        actors=_by(ActorKind.KERNEL, ActorKind.POLICY),
        fields=(_digest("target"), _text("reason_text")),
        identity=("target",),
    ),
    # Claims
    OpSpec(
        OpType.CLAIM_NOTED,
        actors=_POLICY,
        fields=(
            _digest("claim_id"),
            _text("text"),
            _optional(_value("key")),
            _optional(_digest("for_question")),
            _optional(_text("as_of")),
        ),
        identity=("claim_id",),
        rules=("claim_id_matches_key_or_text",),
    ),
    OpSpec(
        OpType.LINK_ANCHORED,
        actors=_KERNEL,
        fields=(
            _digest("claim_id"),
            Field("span", FieldKind.SPAN),
            _choice("polarity", *Polarity),
            _choice("match", *Match),
            _count("n_candidates"),
        ),
        identity=("claim_id", "span", "polarity"),
        rules=("at_least_one_candidate",),
    ),
    OpSpec(
        OpType.HYPOTHESIS_NOTED,
        actors=_by(ActorKind.KERNEL, ActorKind.POLICY),
        fields=(_digest("hyp_id"), _text("text"), _choice("origin", *Origin)),
        identity=("hyp_id",),
        rules=("hyp_id_matches_text",),
    ),
    OpSpec(
        OpType.CLAIM_RETRACTED,
        actors=_POLICY,
        fields=(_digest("claim_id"), _text("reason_text")),
        identity=("claim_id",),
    ),
    # Judgments
    OpSpec(
        OpType.LINK_JUDGED,
        actors=_JUDGE,
        fields=(
            _digest("claim_id"),
            _digest("span_id"),
            _choice("verdict", *Verdict),
            _SCORE,
            _TIER,
        ),
        identity=("claim_id", "span_id", "verdict", "score", "tier"),
        actor_in_identity=True,
    ),
    OpSpec(
        OpType.CLAIMS_EQUATED,
        actors=_JUDGE,
        fields=(_digest("a"), _digest("b"), _SCORE, _TIER),
        identity=("a", "b", "score", "tier"),
        actor_in_identity=True,
        rules=("ordered_pair",),
    ),
    OpSpec(
        OpType.CLAIMS_DISTINGUISHED,
        actors=_JUDGE,
        fields=(_digest("a"), _digest("b"), _SCORE, _TIER),
        identity=("a", "b", "score", "tier"),
        actor_in_identity=True,
        rules=("ordered_pair",),
    ),
    OpSpec(
        OpType.EQUATION_REVOKED,
        actors=_JUDGE,
        fields=(_digest("a"), _digest("b"), _text("reason_text")),
        rules=("ordered_pair",),
    ),
    OpSpec(
        OpType.CONFLICT_RESOLVED,
        actors=_by(ActorKind.JUDGE, ActorKind.POLICY),
        fields=(_digests("claims"), _digests("kept"), _text("rationale_text")),
        rules=("kept_within_conflicting_claims",),
    ),
    # Control and records
    OpSpec(
        OpType.TASK_OPENED,
        actors=_KERNEL,
        fields=(
            _text("question_text"),
            _digest("config_hash"),
            _count("seed"),
            _value("criteria"),
            _value("versions"),
            _optional(_value("parent")),
        ),
        rules=("criteria_are_well_formed",),
    ),
    OpSpec(
        OpType.MODEL_CALLED,
        actors=_KERNEL,
        fields=(
            _choice("role", "policy", "judge", "extractor"),
            _text("model"),
            _digest("params_hash"),
            _digest("input_blob"),
            _digest("output_blob"),
            _count("tokens_in"),
            _count("tokens_cached"),
            _count("tokens_out"),
            _count("wall_ms"),
        ),
    ),
    OpSpec(
        OpType.VIEW_RENDERED,
        actors=_KERNEL,
        fields=(
            _text("renderer"),
            _digest("view_hash"),
            _count("tokens_est"),
            _count("budget"),
            _optional(_value("memo")),
        ),
    ),
    OpSpec(
        OpType.PROPOSAL_REJECTED,
        actors=_KERNEL,
        fields=(_text("kind"), _text("reason_code"), _optional(_value("detail"))),
    ),
    OpSpec(OpType.STOP_REQUESTED, actors=_POLICY),
    OpSpec(
        OpType.STOP_VETOED,
        actors=_KERNEL,
        fields=(Field("reasons", FieldKind.TEXTS),),
        rules=("at_least_one_reason",),
    ),
    OpSpec(OpType.ANSWER_COMMITTED, actors=_KERNEL, fields=(_digest("answer_blob"), _digests("cited"))),
    OpSpec(OpType.CHECKPOINTED, actors=_KERNEL, fields=(_digest("state_hash"),)),
    OpSpec(OpType.TASK_SEALED, actors=_KERNEL),
    # Across tasks
    OpSpec(
        OpType.LEAD_IMPORTED,
        actors=_KERNEL,
        fields=(_text("from_task"), _digest("claim_id"), _digest("hyp_id")),
        identity=("from_task", "claim_id"),
    ),
)

_SPEC_BY_TYPE = {spec.type: spec for spec in _SPECS}


def spec_of(op_type: OpType) -> OpSpec:
    """Return the rules for ``op_type``."""
    return _SPEC_BY_TYPE[op_type]


def vocabulary_document() -> CanonicalValue:
    """Render the whole vocabulary as a canonical value, for other implementations and for audits."""
    return {
        "contract": CONTRACT_VERSION,
        "ops": {spec.type.value: _spec_document(spec) for spec in _SPECS},
    }


def _spec_document(spec: OpSpec) -> CanonicalValue:
    return {
        "actors": sorted(kind.value for kind in spec.actors),
        "fields": [_field_document(field) for field in spec.fields],
        "identity": None if spec.identity is None else list(spec.identity),
        "actor_in_identity": spec.actor_in_identity,
        "rules": list(spec.rules),
    }


def _field_document(field: Field) -> CanonicalValue:
    return {
        "name": field.name,
        "kind": field.kind.value,
        "required": field.required,
        "choices": [str(choice) for choice in field.choices],
    }

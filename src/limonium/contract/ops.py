"""Ops and log entries: checked against the vocabulary on construction, encoded as canonical JSON.

An `Op` that exists is valid: its type, actor, cause and body were checked when it was built. An `Entry`
is an op at a position in a task's log. One entry has exactly one byte form, a line of canonical JSON.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import cast

from .canonical import CanonicalEncodingError, CanonicalValue, canonical_bytes
from .criteria import JUDGE_TIERS, criteria_from
from .hashing import digest_of, is_digest
from .ids import Span, hypothesis_id, keyed_claim_id, query_id, question_id, text_claim_id
from .version import CONTRACT_VERSION
from .vocabulary import ActorKind, Field, FieldKind, OpSpec, OpType, spec_of

MAX_SCORE = 10_000

_ACTORS_WITHOUT_NAME = frozenset({ActorKind.KERNEL, ActorKind.USER})
_ENVELOPE_KEYS = frozenset({"v", "seq", "op_id", "task", "step", "type", "actor", "cause", "at", "body"})
_SPAN_KEYS = frozenset({"text_blob", "start", "end"})
_RESULT_KEYS = frozenset({"url", "raw_blob"})


class OpValidationError(ValueError):
    """An op or a log entry breaks the contract."""


@dataclass(frozen=True, slots=True)
class Op:
    """Something that happened in a task, stated by an actor.

    `actor` is ``kernel``, ``user``, or a kind followed by a name such as ``policy:model@1``. `cause`
    lists the digests of the ops or blobs this op rests on, in increasing order. `body` holds the
    fields the vocabulary defines for `type`; optional fields are left out, never set to null.

    Raises:
        OpValidationError: if any part does not satisfy the vocabulary.
    """

    type: OpType
    task: str
    step: int
    actor: str
    body: Mapping[str, CanonicalValue]
    cause: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        spec = spec_of(self.type)

        _check_envelope_of_op(self, spec)
        _check_body(self, spec)

        object.__setattr__(self, "body", _frozen(self.body))
        object.__setattr__(self, "cause", tuple(self.cause))

        for rule in spec.rules:
            _RULES[rule](self)


@dataclass(frozen=True, slots=True)
class Entry:
    """An op at position `seq` of its task's log, recorded at `at` (Unix milliseconds, UTC).

    `op_id` is derived: a fact gets the same identifier wherever it is recorded, an event gets one
    per position.

    Raises:
        OpValidationError: if `seq` is not a positive integer or `at` is negative.
    """

    seq: int
    at: int
    op: Op
    op_id: str = field(init=False)

    def __post_init__(self) -> None:
        if not _is_integer(self.seq) or self.seq < 1:
            raise OpValidationError(f"seq must be a positive integer, got {self.seq!r}")

        if not _is_integer(self.at) or self.at < 0:
            raise OpValidationError(f"at must be a non-negative integer, got {self.at!r}")

        object.__setattr__(self, "op_id", op_id(self.op, self.seq))


def actor_kind(actor: str) -> ActorKind:
    """Return the kind of ``actor``.

    Raises:
        OpValidationError: if the kind is unknown, a kernel or user actor carries a name, or another
            kind lacks one.
    """
    head, separator, name = actor.partition(":")

    try:
        kind = ActorKind(head)
    except ValueError as error:
        raise OpValidationError(f"unknown actor kind in {actor!r}") from error

    if kind in _ACTORS_WITHOUT_NAME and separator:
        raise OpValidationError(f"the actor {head!r} takes no name, got {actor!r}")

    if kind not in _ACTORS_WITHOUT_NAME and not name:
        raise OpValidationError(f"the actor kind {head!r} needs a name, got {actor!r}")

    return kind


def op_id(op: Op, seq: int) -> str:
    """Identify ``op`` recorded at position ``seq``.

    A fact is identified by its identity fields, so recording it again yields the same identifier.
    An event is identified by its position.
    """
    spec = spec_of(op.type)

    if spec.identity is None:
        return digest_of({"kind": "op", "type": op.type.value, "task": op.task, "seq": seq})

    identity: dict[str, CanonicalValue] = {
        "kind": "op",
        "type": op.type.value,
        "task": op.task,
        "identity": {name: op.body[name] for name in spec.identity},
    }

    if spec.actor_in_identity:
        identity["actor"] = op.actor

    return digest_of(identity)


def encode_entry(entry: Entry) -> dict[str, CanonicalValue]:
    """Return the envelope of ``entry`` as a canonical value."""
    return {
        "v": CONTRACT_VERSION,
        "seq": entry.seq,
        "op_id": entry.op_id,
        "task": entry.op.task,
        "step": entry.op.step,
        "type": entry.op.type.value,
        "actor": entry.op.actor,
        "cause": list(entry.op.cause),
        "at": entry.at,
        "body": entry.op.body,
    }


def decode_entry(envelope: Mapping[str, object]) -> Entry:
    """Rebuild an entry from its envelope.

    Raises:
        OpValidationError: if the envelope has the wrong members, another contract version, an
            unknown op type, an invalid op, or an `op_id` that does not match its content.
    """
    if set(envelope) != _ENVELOPE_KEYS:
        raise OpValidationError(f"an envelope must have exactly the members {sorted(_ENVELOPE_KEYS)}")

    if envelope["v"] != CONTRACT_VERSION or not _is_integer(envelope["v"]):
        raise OpValidationError(f"unsupported contract version {envelope['v']!r}")

    try:
        op_type = OpType(str(envelope["type"]))
    except ValueError as error:
        raise OpValidationError(f"unknown op type {envelope['type']!r}") from error

    op = Op(
        type=op_type,
        task=envelope["task"],  # type: ignore[arg-type]
        step=envelope["step"],  # type: ignore[arg-type]
        actor=envelope["actor"],  # type: ignore[arg-type]
        body=envelope["body"],  # type: ignore[arg-type]
        cause=_cause_of(envelope["cause"]),
    )
    entry = Entry(
        seq=envelope["seq"],  # type: ignore[arg-type]
        at=envelope["at"],  # type: ignore[arg-type]
        op=op,
    )

    if envelope["op_id"] != entry.op_id:
        raise OpValidationError(f"op_id {envelope['op_id']!r} does not match the content of entry {entry.seq}")

    return entry


def entry_line(entry: Entry) -> bytes:
    """Return the one byte form of ``entry``: canonical JSON without a line terminator."""
    return canonical_bytes(encode_entry(entry))


def parse_entry_line(line: bytes) -> Entry:
    """Read an entry from its byte form.

    Raises:
        OpValidationError: if the line is not UTF-8, not JSON, contains a float or a duplicate
            member, is not a valid entry, or is not in canonical form.
    """
    try:
        envelope = json.loads(
            line.decode("utf-8"),
            object_pairs_hook=_object_without_duplicates,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise OpValidationError(f"a log line is not valid JSON in UTF-8: {error}") from error

    if not isinstance(envelope, dict):
        raise OpValidationError("a log line must hold one JSON object")

    entry = decode_entry(envelope)

    if entry_line(entry) != line:
        raise OpValidationError(f"the line of entry {entry.seq} is not in canonical form")

    return entry


def _check_envelope_of_op(op: Op, spec: OpSpec) -> None:
    if not isinstance(op.task, str) or not op.task:
        raise OpValidationError(f"{op.type}: task must be a non-empty string, got {op.task!r}")

    if not _is_integer(op.step) or op.step < 0:
        raise OpValidationError(f"{op.type}: step must be a non-negative integer, got {op.step!r}")

    if not isinstance(op.actor, str):
        raise OpValidationError(f"{op.type}: actor must be a string, got {op.actor!r}")

    if actor_kind(op.actor) not in spec.actors:
        allowed = sorted(kind.value for kind in spec.actors)
        raise OpValidationError(f"{op.type}: the actor {op.actor!r} may not state this op; allowed: {allowed}")

    try:
        _require_increasing_digests(op.cause)
    except ValueError as error:
        raise OpValidationError(f"{op.type}: cause: {error}") from error


def _check_body(op: Op, spec: OpSpec) -> None:
    body = op.body

    if not isinstance(body, Mapping) or not all(isinstance(name, str) for name in body):
        raise OpValidationError(f"{op.type}: the body must be an object with string keys")

    known = {spec_field.name for spec_field in spec.fields}
    unknown = sorted(set(body) - known)

    if unknown:
        raise OpValidationError(f"{op.type}: unknown fields {unknown}")

    for spec_field in spec.fields:
        if spec_field.name not in body:
            if spec_field.required:
                raise OpValidationError(f"{op.type}: the field {spec_field.name!r} is missing")
            continue

        try:
            _CHECKS[spec_field.kind](body[spec_field.name], spec_field)
        except (ValueError, CanonicalEncodingError) as error:
            raise OpValidationError(f"{op.type}: field {spec_field.name!r}: {error}") from error


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_list(value: object) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str | bytes | bytearray)


def _require_digest(value: object, _: Field) -> None:
    if not isinstance(value, str) or not is_digest(value):
        raise ValueError(f"not a digest: {value!r}")


def _require_text(value: object, _: Field) -> None:
    if not isinstance(value, str) or not value:
        raise ValueError(f"not a non-empty string: {value!r}")

    canonical_bytes(value)


def _require_count(value: object, _: Field) -> None:
    if not _is_integer(value) or value < 0:  # type: ignore[operator]
        raise ValueError(f"not a non-negative integer: {value!r}")

    canonical_bytes(value)  # type: ignore[arg-type]


def _require_score(value: object, _: Field) -> None:
    if not _is_integer(value) or not 0 <= value <= MAX_SCORE:  # type: ignore[operator]
        raise ValueError(f"not an integer from 0 to {MAX_SCORE}: {value!r}")


def _require_tier(value: object, _: Field) -> None:
    if not _is_integer(value) or value not in JUDGE_TIERS:
        raise ValueError(f"not one of the tiers {JUDGE_TIERS}: {value!r}")


def _require_span(value: object, _: Field) -> None:
    if not isinstance(value, Mapping) or set(value) != _SPAN_KEYS:
        raise ValueError(f"a span must have exactly the members {sorted(_SPAN_KEYS)}")

    if not isinstance(value["text_blob"], str) or not _is_integer(value["start"]) or not _is_integer(value["end"]):
        raise ValueError("a span needs a string text_blob and integer start and end")

    Span(value["text_blob"], value["start"], value["end"])
    canonical_bytes(dict(value))


def _require_digests(value: object, _: Field) -> None:
    _require_increasing_digests(value)


def _require_increasing_digests(value: object) -> None:
    if not _is_list(value):
        raise ValueError(f"not a list: {value!r}")

    items = list(value)  # type: ignore[call-overload]

    if not all(isinstance(item, str) and is_digest(item) for item in items):
        raise ValueError("every item must be a digest")

    _require_strictly_increasing(items)


def _require_texts(value: object, _: Field) -> None:
    if not _is_list(value):
        raise ValueError(f"not a list: {value!r}")

    items = list(value)  # type: ignore[call-overload]

    if not all(isinstance(item, str) and item for item in items):
        raise ValueError("every item must be a non-empty string")

    canonical_bytes(items)
    _require_strictly_increasing(items)


def _require_strictly_increasing(items: list[str]) -> None:
    # A list that stands for a set has one form: no duplicates, in increasing order.
    if any(not earlier < later for earlier, later in zip(items, items[1:], strict=False)):
        raise ValueError("the items must be distinct and in increasing order")


def _require_choice(value: object, spec_field: Field) -> None:
    if value not in spec_field.choices:
        raise ValueError(f"not one of {list(spec_field.choices)}: {value!r}")


def _require_results(value: object, _: Field) -> None:
    if not _is_list(value):
        raise ValueError(f"not a list: {value!r}")

    for result in value:  # type: ignore[attr-defined]
        if not isinstance(result, Mapping) or not set(result) <= _RESULT_KEYS or "url" not in result:
            raise ValueError("a result needs a url and may have a raw_blob, nothing else")

        _require_text(result["url"], _)

        if "raw_blob" in result:
            _require_digest(result["raw_blob"], _)


def _require_value(value: object, _: Field) -> None:
    if value is None:
        raise ValueError("null is not a value; a field without a value is left out")

    canonical_bytes(value)  # type: ignore[arg-type]


_CHECKS: dict[FieldKind, Callable[[object, Field], None]] = {
    FieldKind.DIGEST: _require_digest,
    FieldKind.TEXT: _require_text,
    FieldKind.COUNT: _require_count,
    FieldKind.SCORE: _require_score,
    FieldKind.TIER: _require_tier,
    FieldKind.SPAN: _require_span,
    FieldKind.DIGESTS: _require_digests,
    FieldKind.TEXTS: _require_texts,
    FieldKind.CHOICE: _require_choice,
    FieldKind.RESULTS: _require_results,
    FieldKind.VALUE: _require_value,
}


def _question_id_matches_text(op: Op) -> None:
    _require_derived(op, "question_id", question_id(op.task, _text_of(op, "text")))


def _query_id_matches_text(op: Op) -> None:
    _require_derived(op, "query_id", query_id(_text_of(op, "tool"), _text_of(op, "text")))


def _claim_id_matches_key_or_text(op: Op) -> None:
    if "key" in op.body:
        expected = keyed_claim_id(op.task, op.body["key"])
    else:
        expected = text_claim_id(op.task, _text_of(op, "text"))

    _require_derived(op, "claim_id", expected)


def _hyp_id_matches_text(op: Op) -> None:
    _require_derived(op, "hyp_id", hypothesis_id(op.task, _text_of(op, "text")))


def _require_derived(op: Op, name: str, expected: str) -> None:
    if op.body[name] != expected:
        raise OpValidationError(f"{op.type}: {name} does not match the content it is derived from")


def _text_of(op: Op, name: str) -> str:
    # The field kind has already established that this field holds a string.
    return cast(str, op.body[name])


def _ordered_pair(op: Op) -> None:
    if not op.body["a"] < op.body["b"]:  # type: ignore[operator]
        raise OpValidationError(f"{op.type}: a pair of claims is written with the smaller identifier first")


def _kept_within_conflicting_claims(op: Op) -> None:
    claims = set(op.body["claims"])  # type: ignore[arg-type]
    kept = set(op.body["kept"])  # type: ignore[arg-type]

    if not claims:
        raise OpValidationError(f"{op.type}: a conflict involves at least one claim")

    if not kept <= claims:
        raise OpValidationError(f"{op.type}: the kept claims must be among the conflicting claims")


def _at_least_one_candidate(op: Op) -> None:
    if op.body["n_candidates"] == 0:
        raise OpValidationError(f"{op.type}: an anchored quote has at least one candidate")


def _at_least_one_reason(op: Op) -> None:
    if not op.body["reasons"]:
        raise OpValidationError(f"{op.type}: a veto states at least one reason")


def _new_blob_differs_from_old(op: Op) -> None:
    if op.body["old_raw_blob"] == op.body["new_raw_blob"]:
        raise OpValidationError(f"{op.type}: a source is invalidated only by different content")


def _by_claims_only_when_answered(op: Op) -> None:
    answered = op.body["outcome"] == "answered"

    if answered and not op.body.get("by_claims"):
        raise OpValidationError(f"{op.type}: a question is answered by at least one claim")

    if not answered and "by_claims" in op.body:
        raise OpValidationError(f"{op.type}: only an answered question names the claims that close it")


def _criteria_are_well_formed(op: Op) -> None:
    try:
        criteria_from(op.body["criteria"])
    except ValueError as error:
        raise OpValidationError(f"{op.type}: {error}") from error


_RULES: dict[str, Callable[[Op], None]] = {
    "by_claims_only_when_answered": _by_claims_only_when_answered,
    "criteria_are_well_formed": _criteria_are_well_formed,
    "question_id_matches_text": _question_id_matches_text,
    "query_id_matches_text": _query_id_matches_text,
    "claim_id_matches_key_or_text": _claim_id_matches_key_or_text,
    "hyp_id_matches_text": _hyp_id_matches_text,
    "ordered_pair": _ordered_pair,
    "kept_within_conflicting_claims": _kept_within_conflicting_claims,
    "at_least_one_candidate": _at_least_one_candidate,
    "at_least_one_reason": _at_least_one_reason,
    "new_blob_differs_from_old": _new_blob_differs_from_old,
}


def _frozen(value: object) -> CanonicalValue:
    """Copy a canonical value into a form that cannot be changed through the op."""
    if isinstance(value, Mapping):
        return MappingProxyType({name: _frozen(item) for name, item in value.items()})

    if _is_list(value):
        return tuple(_frozen(item) for item in value)  # type: ignore[attr-defined]

    return value  # type: ignore[return-value]


def _cause_of(value: object) -> tuple[str, ...]:
    if not _is_list(value):
        raise OpValidationError(f"cause must be a list, got {value!r}")

    return tuple(value)  # type: ignore[arg-type]


def _object_without_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    members = dict(pairs)

    if len(members) != len(pairs):
        raise OpValidationError("a JSON object in a log line repeats a member")

    return members


def _reject_number(text: str) -> object:
    raise OpValidationError(f"a log line may hold integers only, got {text}")

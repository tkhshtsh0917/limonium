"""Ops and entries: every type round-trips, identity follows the vocabulary, violations are rejected."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from op_examples import (
    CLAIM,
    EXAMPLES,
    FIRST_CLAIM,
    KERNEL,
    POLICY,
    SECOND_CLAIM,
    SPAN,
    TASK,
    digest,
    example_body,
    example_op,
    op_with,
    op_without,
)

from limonium.contract import (
    MAX_SAFE_INTEGER,
    ActorKind,
    Entry,
    Op,
    OpType,
    OpValidationError,
    actor_kind,
    canonical_bytes,
    entry_line,
    keyed_claim_id,
    op_id,
    parse_entry_line,
    spec_of,
    vocabulary_document,
)

GOLDEN_VOCABULARY = Path(__file__).parent / "golden" / "vocabulary.json"
AT = 1764403200000

FACTS = [op_type for op_type in OpType if spec_of(op_type).identity is not None]
EVENTS = [op_type for op_type in OpType if spec_of(op_type).identity is None]


def test_every_op_type_has_an_example() -> None:
    assert set(EXAMPLES) == set(OpType)


def test_the_vocabulary_matches_its_stored_copy() -> None:
    stored = json.loads(GOLDEN_VOCABULARY.read_text(encoding="utf-8"))

    assert json.loads(canonical_bytes(vocabulary_document())) == stored


@pytest.mark.parametrize("op_type", list(OpType))
def test_identity_fields_are_required_fields_of_the_op(op_type: OpType) -> None:
    spec = spec_of(op_type)
    required = {field.name for field in spec.fields if field.required}

    assert set(spec.identity or ()) <= required


@pytest.mark.parametrize("op_type", list(OpType))
def test_a_valid_entry_survives_its_byte_form(op_type: OpType) -> None:
    entry = Entry(seq=7, at=AT, op=example_op(op_type))

    line = entry_line(entry)
    parsed = parse_entry_line(line)

    assert parsed == entry
    assert entry_line(parsed) == line
    assert json.loads(line)["op_id"] == entry.op_id


@pytest.mark.parametrize("op_type", FACTS)
def test_a_fact_has_one_identifier_wherever_it_is_recorded(op_type: OpType) -> None:
    early = Entry(seq=3, at=AT, op=example_op(op_type, step=1))
    late = Entry(seq=90, at=AT + 5000, op=example_op(op_type, step=8))

    assert early.op_id == late.op_id


@pytest.mark.parametrize("op_type", EVENTS)
def test_an_event_has_one_identifier_per_position(op_type: OpType) -> None:
    op = example_op(op_type)

    assert op_id(op, 3) != op_id(op, 4)
    assert op_id(op, 3) == Entry(seq=3, at=AT, op=op).op_id


def test_a_claim_noted_again_for_another_question_is_the_same_fact() -> None:
    first = example_op(OpType.CLAIM_NOTED)
    again = op_without(OpType.CLAIM_NOTED, "for_question")

    assert op_id(first, 1) == op_id(again, 2)


def test_the_same_judgment_by_another_judge_is_another_fact() -> None:
    body = example_body(OpType.LINK_JUDGED)
    by_model = Op(type=OpType.LINK_JUDGED, task=TASK, step=1, actor="judge:nli@1", body=body)
    by_llm = Op(type=OpType.LINK_JUDGED, task=TASK, step=1, actor="judge:llm@1", body=body)

    assert op_id(by_model, 1) != op_id(by_llm, 1)


def test_the_same_fact_in_another_task_is_another_op() -> None:
    body = example_body(OpType.TEXT_EXTRACTED)
    here = Op(type=OpType.TEXT_EXTRACTED, task="task-1", step=1, actor=KERNEL, body=body)
    there = Op(type=OpType.TEXT_EXTRACTED, task="task-2", step=1, actor=KERNEL, body=body)

    assert op_id(here, 1) != op_id(there, 1)


def test_a_claim_with_a_key_is_identified_by_the_key() -> None:
    key = {"entity": "company", "attribute": "founder"}

    op = op_with(OpType.CLAIM_NOTED, key=key, claim_id=keyed_claim_id(TASK, key))

    assert op.body["claim_id"] == keyed_claim_id(TASK, {"attribute": "founder", "entity": "company"})


def test_an_op_cannot_be_changed_through_the_body_it_was_built_from() -> None:
    body = example_body(OpType.QUERY_RETURNED)
    op = Op(type=OpType.QUERY_RETURNED, task=TASK, step=1, actor=KERNEL, body=body)

    body["wall_ms"] = 99
    body["results"].append({"url": "https://example.org/late"})  # type: ignore[union-attr]

    assert op.body["wall_ms"] == 80
    assert len(op.body["results"]) == 2  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        op.body["wall_ms"] = 0  # type: ignore[index]


def criteria(**changes: object) -> dict[str, object]:
    return {"required_tier": 2, "min_sources": 1, **changes}


BODY_VIOLATIONS: list[tuple[str, Callable[[], Op]]] = [
    ("unknown field", lambda: op_with(OpType.CLAIM_NOTED, extra=1)),
    ("missing required field", lambda: op_without(OpType.LINK_ANCHORED, "span")),
    ("optional field set to null", lambda: op_with(OpType.QUESTION_OPENED, parent=None)),
    ("optional value set to null", lambda: op_with(OpType.PROPOSAL_REJECTED, detail=None)),
    ("uppercase digest", lambda: op_with(OpType.CHECKPOINTED, state_hash="A" * 64)),
    ("short digest", lambda: op_with(OpType.CHECKPOINTED, state_hash="a" * 63)),
    ("boolean where a count is expected", lambda: op_with(OpType.SOURCE_FETCHED, http_status=True)),
    ("float where a count is expected", lambda: op_with(OpType.SOURCE_FETCHED, wall_ms=1.5)),
    ("negative count", lambda: op_with(OpType.QUERY_RETURNED, wall_ms=-1)),
    ("count beyond the exact range", lambda: op_with(OpType.TASK_OPENED, seed=MAX_SAFE_INTEGER + 1)),
    ("score above the maximum", lambda: op_with(OpType.LINK_JUDGED, score=10_001)),
    ("score that is a float", lambda: op_with(OpType.LINK_JUDGED, score=0.9)),
    ("unknown tier", lambda: op_with(OpType.LINK_JUDGED, tier=3)),
    ("unknown choice", lambda: op_with(OpType.LINK_ANCHORED, polarity="maybe")),
    ("empty text", lambda: op_with(OpType.CLAIM_RETRACTED, reason_text="")),
    ("text with a lone surrogate", lambda: op_with(OpType.CLAIM_RETRACTED, reason_text="\ud800")),
    ("span with an extra member", lambda: op_with(OpType.LINK_ANCHORED, span={**SPAN, "note": "x"})),
    ("span with an empty range", lambda: op_with(OpType.LINK_ANCHORED, span={**SPAN, "end": 10})),
    ("digests out of order", lambda: op_with(OpType.CONFLICT_RESOLVED, claims=[SECOND_CLAIM, FIRST_CLAIM])),
    ("repeated digest", lambda: op_with(OpType.ANSWER_COMMITTED, cited=[CLAIM, CLAIM])),
    ("string where a list is expected", lambda: op_with(OpType.ANSWER_COMMITTED, cited=CLAIM)),
    ("result without a url", lambda: op_with(OpType.QUERY_RETURNED, results=[{"raw_blob": digest("a")}])),
    ("result with an extra member", lambda: op_with(OpType.QUERY_RETURNED, results=[{"url": "u", "rank": 1}])),
    ("value with a float inside", lambda: op_with(OpType.PROPOSAL_REJECTED, detail={"score": 0.5})),
    ("veto without a reason", lambda: op_with(OpType.STOP_VETOED, reasons=[])),
    ("reasons out of order", lambda: op_with(OpType.STOP_VETOED, reasons=["b", "a"])),
    ("pair with the larger claim first", lambda: op_with(OpType.CLAIMS_EQUATED, a=SECOND_CLAIM, b=FIRST_CLAIM)),
    ("pair of one claim", lambda: op_with(OpType.CLAIMS_DISTINGUISHED, a=FIRST_CLAIM, b=FIRST_CLAIM)),
    ("kept claim outside the conflict", lambda: op_with(OpType.CONFLICT_RESOLVED, kept=[digest("9")])),
    ("conflict without a claim", lambda: op_with(OpType.CONFLICT_RESOLVED, claims=[], kept=[])),
    ("answered question without a claim", lambda: op_without(OpType.QUESTION_CLOSED, "by_claims")),
    ("answered question with no claims listed", lambda: op_with(OpType.QUESTION_CLOSED, by_claims=[])),
    ("abandoned question that names claims", lambda: op_with(OpType.QUESTION_CLOSED, outcome="abandoned")),
    ("criteria with an unknown tier", lambda: op_with(OpType.TASK_OPENED, criteria=criteria(required_tier=3))),
    ("criteria that need no source", lambda: op_with(OpType.TASK_OPENED, criteria=criteria(min_sources=0))),
    ("criteria with an extra member", lambda: op_with(OpType.TASK_OPENED, criteria=criteria(note=1))),
    ("criteria that are not an object", lambda: op_with(OpType.TASK_OPENED, criteria=[2, 1])),
    ("anchored quote without a candidate", lambda: op_with(OpType.LINK_ANCHORED, n_candidates=0)),
    ("invalidation by the same content", lambda: op_with(OpType.SOURCE_INVALIDATED, new_raw_blob=digest("a"))),
    ("question_id of another text", lambda: op_with(OpType.QUESTION_OPENED, text="Another question?")),
    ("query_id of another tool", lambda: op_with(OpType.QUERY_ISSUED, tool="other")),
    ("claim_id of another text", lambda: op_with(OpType.CLAIM_NOTED, text="Another claim.")),
    ("claim_id of the text when a key is given", lambda: op_with(OpType.CLAIM_NOTED, key=["x", "y"])),
    ("hyp_id of another text", lambda: op_with(OpType.HYPOTHESIS_NOTED, text="Another guess.")),
]


@pytest.mark.parametrize("build", [build for _, build in BODY_VIOLATIONS], ids=[name for name, _ in BODY_VIOLATIONS])
def test_a_body_that_breaks_the_vocabulary_is_rejected(build: Callable[[], Op]) -> None:
    with pytest.raises(OpValidationError):
        build()


def build_claim(**changes: object) -> Op:
    arguments: dict[str, object] = {
        "type": OpType.CLAIM_NOTED,
        "task": TASK,
        "step": 1,
        "actor": POLICY,
        "body": example_body(OpType.CLAIM_NOTED),
    }
    arguments.update(changes)

    return Op(**arguments)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "changes",
    [
        {"actor": "kernel"},
        {"actor": "policy"},
        {"actor": "policy:"},
        {"actor": "kernel:1"},
        {"actor": "robot:1"},
        {"actor": 7},
        {"task": ""},
        {"task": 1},
        {"step": -1},
        {"step": True},
        {"step": "1"},
        {"body": [("claim_id", CLAIM)]},
        {"cause": ("not-a-digest",)},
        {"cause": (digest("b"), digest("a"))},
        {"cause": (digest("a"), digest("a"))},
    ],
    ids=[
        "actor that may not state the op",
        "actor kind without a name",
        "actor kind with an empty name",
        "kernel with a name",
        "unknown actor kind",
        "actor that is not a string",
        "empty task",
        "task that is not a string",
        "negative step",
        "boolean step",
        "step that is a string",
        "body that is not an object",
        "cause that is not a digest",
        "causes out of order",
        "repeated cause",
    ],
)
def test_an_op_with_a_malformed_envelope_is_rejected(changes: dict[str, object]) -> None:
    with pytest.raises(OpValidationError):
        build_claim(**changes)


def test_causes_are_kept_in_increasing_order() -> None:
    op = build_claim(cause=[digest("a"), digest("b")])

    assert op.cause == (digest("a"), digest("b"))


@pytest.mark.parametrize(
    ("seq", "at"),
    [(0, AT), (-1, AT), (True, AT), (1.0, AT), (1, -1), (1, False)],
    ids=["zero seq", "negative seq", "boolean seq", "float seq", "negative time", "boolean time"],
)
def test_an_entry_at_an_impossible_position_or_time_is_rejected(seq: int, at: int) -> None:
    with pytest.raises(OpValidationError):
        Entry(seq=seq, at=at, op=example_op(OpType.TASK_SEALED))


def valid_line() -> bytes:
    return entry_line(Entry(seq=7, at=AT, op=example_op(OpType.SOURCE_FETCHED)))


def recoded(change: Callable[[dict[str, object]], None]) -> bytes:
    """A canonical line whose envelope was changed after encoding."""
    envelope = json.loads(valid_line())
    change(envelope)

    return canonical_bytes(envelope)


def members_reversed(line: bytes) -> bytes:
    """The same envelope without whitespace, with its members in the opposite order."""
    envelope = dict(reversed(list(json.loads(line).items())))

    return json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def set_member(name: str, value: object) -> Callable[[dict[str, object]], None]:
    def change(envelope: dict[str, object]) -> None:
        envelope[name] = value

    return change


def drop_member(name: str) -> Callable[[dict[str, object]], None]:
    def change(envelope: dict[str, object]) -> None:
        del envelope[name]

    return change


LINE_VIOLATIONS: list[tuple[str, Callable[[], bytes]]] = [
    ("bytes that are not UTF-8", lambda: b"\xff\xfe"),
    ("text that is not JSON", lambda: b"{not json"),
    ("array instead of an object", lambda: b"[]"),
    ("repeated member", lambda: valid_line()[:-1] + b',"v":0}'),
    ("float in the body", lambda: valid_line().replace(b'"wall_ms":120', b'"wall_ms":120.0')),
    ("exponent in the body", lambda: valid_line().replace(b'"wall_ms":120', b'"wall_ms":12e1')),
    ("insignificant whitespace", lambda: valid_line().replace(b'"seq":7', b'"seq": 7')),
    ("members out of order", lambda: members_reversed(valid_line())),
    ("another contract version", lambda: recoded(set_member("v", 1))),
    ("boolean contract version", lambda: recoded(set_member("v", False))),
    ("unknown op type", lambda: recoded(set_member("type", "SOURCE_IMAGINED"))),
    ("op type that is not a string", lambda: recoded(set_member("type", 5))),
    ("op_id of other content", lambda: recoded(set_member("op_id", digest("0")))),
    ("op_id not recomputed after a move", lambda: recoded(set_member("seq", 8))),
    ("missing member", lambda: recoded(drop_member("cause"))),
    ("extra member", lambda: recoded(set_member("note", "x"))),
    ("cause that is not a list", lambda: recoded(set_member("cause", digest("a")))),
    ("invalid op inside", lambda: recoded(set_member("actor", "kernel"))),
]


@pytest.mark.parametrize("build", [build for _, build in LINE_VIOLATIONS], ids=[name for name, _ in LINE_VIOLATIONS])
def test_a_line_that_is_not_the_byte_form_of_a_valid_entry_is_rejected(build: Callable[[], bytes]) -> None:
    with pytest.raises(OpValidationError):
        parse_entry_line(build())


@pytest.mark.parametrize(
    ("actor", "kind"),
    [
        ("kernel", ActorKind.KERNEL),
        ("user", ActorKind.USER),
        ("policy:model@1", ActorKind.POLICY),
        ("judge:nli@2", ActorKind.JUDGE),
        ("tool:search@1", ActorKind.TOOL),
        ("tool:a:b", ActorKind.TOOL),
    ],
)
def test_the_kind_of_an_actor_is_the_part_before_the_first_colon(actor: str, kind: ActorKind) -> None:
    assert actor_kind(actor) == kind

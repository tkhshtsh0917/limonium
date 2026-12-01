"""One valid op of every type, with identifiers that agree with their content."""

from __future__ import annotations

import copy

from limonium.contract import (
    CanonicalValue,
    Op,
    OpType,
    Span,
    hypothesis_id,
    query_id,
    question_id,
    span_id,
    text_claim_id,
)

TASK = "task-1"
POLICY = "policy:model@1"
JUDGE = "judge:nli@1"
TOOL_ACTOR = "tool:fetch@1"
KERNEL = "kernel"


def digest(character: str) -> str:
    """A well-formed digest made of one repeated hexadecimal character."""
    return character * 64


QUESTION_TEXT = "Who founded the company?"
QUESTION = question_id(TASK, QUESTION_TEXT)

CLAIM_TEXT = "The company was founded by X."
CLAIM = text_claim_id(TASK, CLAIM_TEXT)
OTHER_CLAIM = text_claim_id(TASK, "The company was founded by Y.")
FIRST_CLAIM, SECOND_CLAIM = sorted([CLAIM, OTHER_CLAIM])

SEARCH_TOOL = "search"
QUERY_TEXT = "company founder"
QUERY = query_id(SEARCH_TOOL, QUERY_TEXT)

HYPOTHESIS_TEXT = "The founder may be X."
HYPOTHESIS = hypothesis_id(TASK, HYPOTHESIS_TEXT)

SPAN: dict[str, CanonicalValue] = {"text_blob": digest("b"), "start": 10, "end": 42}
SPAN_ID = span_id(Span(digest("b"), 10, 42))

URL = "https://example.org/a"

EXAMPLES: dict[OpType, tuple[str, dict[str, CanonicalValue]]] = {
    OpType.SOURCE_FETCHED: (
        TOOL_ACTOR,
        {
            "url": URL,
            "site": "example.org",
            "raw_blob": digest("a"),
            "http_status": 200,
            "fetched_at": 1764403200000,
            "wall_ms": 120,
        },
    ),
    OpType.TEXT_EXTRACTED: (KERNEL, {"raw_blob": digest("a"), "text_blob": digest("b"), "extractor": "plain@1"}),
    OpType.SOURCE_INVALIDATED: (KERNEL, {"url": URL, "old_raw_blob": digest("a"), "new_raw_blob": digest("c")}),
    OpType.QUESTION_OPENED: (POLICY, {"question_id": QUESTION, "text": QUESTION_TEXT}),
    OpType.QUESTION_CLOSED: (POLICY, {"question_id": QUESTION, "outcome": "answered", "by_claims": [CLAIM]}),
    OpType.QUERY_ISSUED: (
        POLICY,
        {"query_id": QUERY, "text": QUERY_TEXT, "tool": SEARCH_TOOL, "for_question": QUESTION},
    ),
    OpType.QUERY_RETURNED: (
        KERNEL,
        {
            "query_id": QUERY,
            "results": [{"url": URL, "raw_blob": digest("a")}, {"url": "https://example.org/b"}],
            "wall_ms": 80,
        },
    ),
    OpType.DEAD_END_NOTED: (POLICY, {"target": QUERY, "reason_text": "No new documents."}),
    OpType.CLAIM_NOTED: (POLICY, {"claim_id": CLAIM, "text": CLAIM_TEXT, "for_question": QUESTION}),
    OpType.LINK_ANCHORED: (
        KERNEL,
        {"claim_id": CLAIM, "span": SPAN, "polarity": "support", "match": "exact", "n_candidates": 1},
    ),
    OpType.HYPOTHESIS_NOTED: (POLICY, {"hyp_id": HYPOTHESIS, "text": HYPOTHESIS_TEXT, "origin": "parametric"}),
    OpType.CLAIM_RETRACTED: (POLICY, {"claim_id": CLAIM, "reason_text": "Superseded."}),
    OpType.LINK_JUDGED: (
        JUDGE,
        {"claim_id": CLAIM, "span_id": SPAN_ID, "verdict": "entails", "score": 9100, "tier": 1},
    ),
    OpType.CLAIMS_EQUATED: (JUDGE, {"a": FIRST_CLAIM, "b": SECOND_CLAIM, "score": 9500, "tier": 1}),
    OpType.CLAIMS_DISTINGUISHED: (JUDGE, {"a": FIRST_CLAIM, "b": SECOND_CLAIM, "score": 300, "tier": 1}),
    OpType.EQUATION_REVOKED: (JUDGE, {"a": FIRST_CLAIM, "b": SECOND_CLAIM, "reason_text": "Different years."}),
    OpType.CONFLICT_RESOLVED: (
        JUDGE,
        {"claims": [FIRST_CLAIM, SECOND_CLAIM], "kept": [FIRST_CLAIM], "rationale_text": "The primary source."},
    ),
    OpType.TASK_OPENED: (
        KERNEL,
        {
            "question_text": QUESTION_TEXT,
            "config_hash": digest("d"),
            "seed": 42,
            "criteria": {"required_tier": 2, "min_sources": 1},
            "versions": {"contract": 0, "norm": "v1"},
        },
    ),
    OpType.MODEL_CALLED: (
        KERNEL,
        {
            "role": "policy",
            "model": "model@1",
            "params_hash": digest("e"),
            "input_blob": digest("f"),
            "output_blob": digest("0"),
            "tokens_in": 1200,
            "tokens_cached": 800,
            "tokens_out": 150,
            "wall_ms": 2300,
        },
    ),
    OpType.VIEW_RENDERED: (
        KERNEL,
        {"renderer": "ledger@0", "view_hash": digest("1"), "tokens_est": 1200, "budget": 8000},
    ),
    OpType.PROPOSAL_REJECTED: (
        KERNEL,
        {"kind": "link", "reason_code": "quote_not_found", "detail": {"quote": "founded in 1999"}},
    ),
    OpType.STOP_REQUESTED: (POLICY, {}),
    OpType.STOP_VETOED: (KERNEL, {"reasons": ["required_open"]}),
    OpType.ANSWER_COMMITTED: (KERNEL, {"answer_blob": digest("2"), "cited": [CLAIM]}),
    OpType.CHECKPOINTED: (KERNEL, {"state_hash": digest("3")}),
    OpType.RUN_RESUMED: (KERNEL, {}),
    OpType.TASK_SEALED: (KERNEL, {}),
    OpType.LEAD_IMPORTED: (KERNEL, {"from_task": "task-0", "claim_id": digest("4"), "hyp_id": HYPOTHESIS}),
}


def example_body(op_type: OpType) -> dict[str, CanonicalValue]:
    """A fresh copy of the valid body for ``op_type``, safe to change."""
    return copy.deepcopy(EXAMPLES[op_type][1])


def example_op(op_type: OpType, *, step: int = 1) -> Op:
    """The valid op of ``op_type``."""
    actor, _ = EXAMPLES[op_type]

    return Op(type=op_type, task=TASK, step=step, actor=actor, body=example_body(op_type))


def op_with(op_type: OpType, **changes: object) -> Op:
    """The valid op of ``op_type`` with some body fields replaced."""
    actor, _ = EXAMPLES[op_type]
    body: dict[str, object] = dict(example_body(op_type))
    body.update(changes)

    return Op(type=op_type, task=TASK, step=1, actor=actor, body=body)  # type: ignore[arg-type]


def op_without(op_type: OpType, name: str) -> Op:
    """The valid op of ``op_type`` with one body field removed."""
    actor, _ = EXAMPLES[op_type]
    body = example_body(op_type)
    del body[name]

    return Op(type=op_type, task=TASK, step=1, actor=actor, body=body)

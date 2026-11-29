"""Reading the body of an op, and the requirements that several ops share."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import cast

from ..derive import citable_claims
from ..ids import Span
from ..ops import Op
from ..state import (
    State,
)
from .violations import LogInvariantError, Violation


def _text(op: Op, name: str) -> str:
    return cast(str, op.body[name])


def _optional_text(op: Op, name: str) -> str | None:
    return cast("str | None", op.body.get(name))


def _count(op: Op, name: str) -> int:
    return cast(int, op.body[name])


def _texts(op: Op, name: str) -> tuple[str, ...]:
    return cast("tuple[str, ...]", op.body.get(name, ()))


def _results(op: Op) -> tuple[Mapping[str, str], ...]:
    return cast("tuple[Mapping[str, str], ...]", op.body["results"])


def _span(op: Op) -> Span:
    span = cast("Mapping[str, object]", op.body["span"])

    return Span(cast(str, span["text_blob"]), cast(int, span["start"]), cast(int, span["end"]))


def _pair(op: Op) -> tuple[str, str]:
    return _text(op, "a"), _text(op, "b")


def _require_question(state: State, question_id: str | None) -> None:
    if question_id is not None and question_id not in state.questions:
        raise LogInvariantError(Violation.UNKNOWN_QUESTION, f"no question {question_id} has been opened")


def _require_claims(state: State, claim_ids: Iterable[str]) -> None:
    for claim_id in claim_ids:
        if claim_id not in state.claims:
            raise LogInvariantError(Violation.UNKNOWN_CLAIM, f"no claim {claim_id} has been noted")


def _require_citable(state: State, claim_ids: Iterable[str]) -> None:
    not_citable = sorted(set(claim_ids) - citable_claims(state))

    if not_citable:
        raise LogInvariantError(Violation.CLAIMS_NOT_CITABLE, f"not citable at this point: {not_citable}")

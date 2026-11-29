"""Reading the body of an op, and the requirements that several ops share."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import cast

from ..derive import citable_claims
from ..ids import Span
from ..ops import Op
from ..state import State
from .violations import LogInvariantError, Violation


def text_of(op: Op, name: str) -> str:
    """Return the text that the body of ``op`` holds under ``name``."""
    return cast(str, op.body[name])


def optional_text_of(op: Op, name: str) -> str | None:
    """Return the text that the body of ``op`` holds under ``name``, or `None` if it holds none."""
    return cast("str | None", op.body.get(name))


def count_of(op: Op, name: str) -> int:
    """Return the number that the body of ``op`` holds under ``name``."""
    return cast(int, op.body[name])


def texts_of(op: Op, name: str) -> tuple[str, ...]:
    """Return the texts that the body of ``op`` holds under ``name``; none if the field is left out."""
    return cast("tuple[str, ...]", op.body.get(name, ()))


def results_of(op: Op) -> tuple[Mapping[str, str], ...]:
    """Return the results that a `QUERY_RETURNED` reports."""
    return cast("tuple[Mapping[str, str], ...]", op.body["results"])


def span_of(op: Op) -> Span:
    """Return the span that a `LINK_ANCHORED` or a `LINK_JUDGED` names."""
    span = cast("Mapping[str, object]", op.body["span"])

    return Span(cast(str, span["text_blob"]), cast(int, span["start"]), cast(int, span["end"]))


def pair_of(op: Op) -> tuple[str, str]:
    """Return the two claims that an op about a pair of claims names."""
    return text_of(op, "a"), text_of(op, "b")


def require_question(state: State, question_id: str | None) -> None:
    """Raise unless the question has been opened. No question at all is fine."""
    if question_id is not None and question_id not in state.questions:
        raise LogInvariantError(Violation.UNKNOWN_QUESTION, f"no question {question_id} has been opened")


def require_claims(state: State, claim_ids: Iterable[str]) -> None:
    """Raise unless every one of the claims has been noted."""
    for claim_id in claim_ids:
        if claim_id not in state.claims:
            raise LogInvariantError(Violation.UNKNOWN_CLAIM, f"no claim {claim_id} has been noted")


def require_citable(state: State, claim_ids: Iterable[str]) -> None:
    """Raise unless every one of the claims can be cited at this point."""
    not_citable = sorted(set(claim_ids) - citable_claims(state))

    if not_citable:
        raise LogInvariantError(Violation.CLAIMS_NOT_CITABLE, f"not citable at this point: {not_citable}")

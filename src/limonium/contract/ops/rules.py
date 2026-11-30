"""The rules that tie the fields of an op to one another, by the names the vocabulary uses for them."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, cast

from ..criteria import criteria_from
from ..ids import hypothesis_id, keyed_claim_id, query_id, question_id, text_claim_id
from .errors import OpValidationError
from .purposes import PURPOSE_RULES

if TYPE_CHECKING:
    from .model import Op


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


RULES: dict[str, Callable[[Op], None]] = {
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
    **PURPOSE_RULES,
}

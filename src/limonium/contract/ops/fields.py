"""Checking the value of a field against the kind the vocabulary gives it."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from ..canonical import canonical_bytes
from ..criteria import JUDGE_TIERS
from ..hashing import is_digest
from ..ids import Span
from ..vocabulary import Field, FieldKind

MAX_SCORE = 10_000


_SPAN_KEYS = frozenset({"text_blob", "start", "end"})


_RESULT_KEYS = frozenset({"url", "raw_blob"})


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

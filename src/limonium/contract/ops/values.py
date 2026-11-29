"""Checking a single value of a field against its kind: digests, texts, counts, scores, tiers, spans and choices."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from ..canonical import canonical_bytes
from ..criteria import JUDGE_TIERS
from ..hashing import is_digest
from ..ids import Span
from ..vocabulary import Field, FieldKind

MAX_SCORE = 10_000

_SPAN_KEYS = frozenset({"text_blob", "start", "end"})


def is_integer(value: object) -> bool:
    """Tell whether ``value`` is an integer. A boolean is not one."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_list(value: object) -> bool:
    """Tell whether ``value`` is a list or a tuple. A string is not one."""
    return isinstance(value, Sequence) and not isinstance(value, str | bytes | bytearray)


def require_digest(value: object, _: Field) -> None:
    """Raise unless ``value`` is a digest."""
    if not isinstance(value, str) or not is_digest(value):
        raise ValueError(f"not a digest: {value!r}")


def require_text(value: object, _: Field) -> None:
    """Raise unless ``value`` is a non-empty string that can be encoded."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"not a non-empty string: {value!r}")

    canonical_bytes(value)


def _require_count(value: object, _: Field) -> None:
    if not is_integer(value) or value < 0:  # type: ignore[operator]
        raise ValueError(f"not a non-negative integer: {value!r}")

    canonical_bytes(value)  # type: ignore[arg-type]


def _require_score(value: object, _: Field) -> None:
    if not is_integer(value) or not 0 <= value <= MAX_SCORE:  # type: ignore[operator]
        raise ValueError(f"not an integer from 0 to {MAX_SCORE}: {value!r}")


def _require_tier(value: object, _: Field) -> None:
    if not is_integer(value) or value not in JUDGE_TIERS:
        raise ValueError(f"not one of the tiers {JUDGE_TIERS}: {value!r}")


def _require_span(value: object, _: Field) -> None:
    if not isinstance(value, Mapping) or set(value) != _SPAN_KEYS:
        raise ValueError(f"a span must have exactly the members {sorted(_SPAN_KEYS)}")

    if not isinstance(value["text_blob"], str) or not is_integer(value["start"]) or not is_integer(value["end"]):
        raise ValueError("a span needs a string text_blob and integer start and end")

    Span(value["text_blob"], value["start"], value["end"])
    canonical_bytes(dict(value))


def _require_choice(value: object, spec_field: Field) -> None:
    if value not in spec_field.choices:
        raise ValueError(f"not one of {list(spec_field.choices)}: {value!r}")


def _require_value(value: object, _: Field) -> None:
    if value is None:
        raise ValueError("null is not a value; a field without a value is left out")

    canonical_bytes(value)  # type: ignore[arg-type]


# Which check each of the kinds of field this module is about gets.
VALUE_CHECKS: dict[FieldKind, Callable[[object, Field], None]] = {
    FieldKind.DIGEST: require_digest,
    FieldKind.TEXT: require_text,
    FieldKind.COUNT: _require_count,
    FieldKind.SCORE: _require_score,
    FieldKind.TIER: _require_tier,
    FieldKind.SPAN: _require_span,
    FieldKind.CHOICE: _require_choice,
    FieldKind.VALUE: _require_value,
}

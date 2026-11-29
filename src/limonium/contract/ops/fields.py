"""Which check each kind of field gets."""

from __future__ import annotations

from collections.abc import Callable

from ..vocabulary import Field, FieldKind
from .lists import require_digests, require_results, require_texts
from .values import (
    require_choice,
    require_count,
    require_digest,
    require_score,
    require_span,
    require_text,
    require_tier,
    require_value,
)

FIELD_CHECKS: dict[FieldKind, Callable[[object, Field], None]] = {
    FieldKind.DIGEST: require_digest,
    FieldKind.TEXT: require_text,
    FieldKind.COUNT: require_count,
    FieldKind.SCORE: require_score,
    FieldKind.TIER: require_tier,
    FieldKind.SPAN: require_span,
    FieldKind.DIGESTS: require_digests,
    FieldKind.TEXTS: require_texts,
    FieldKind.CHOICE: require_choice,
    FieldKind.RESULTS: require_results,
    FieldKind.VALUE: require_value,
}

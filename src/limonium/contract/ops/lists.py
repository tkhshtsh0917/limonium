"""Checking a field that holds a list: digests, texts and the results of a search."""

from __future__ import annotations

from collections.abc import Callable, Mapping

from ..canonical import canonical_bytes
from ..hashing import is_digest
from ..vocabulary import Field, FieldKind
from .values import is_list, require_digest, require_text

_RESULT_KEYS = frozenset({"url", "raw_blob"})


def _require_digests(value: object, _: Field) -> None:
    require_increasing_digests(value)


def require_increasing_digests(value: object) -> None:
    """Raise unless ``value`` is a list of digests in strictly increasing order."""
    if not is_list(value):
        raise ValueError(f"not a list: {value!r}")

    items = list(value)  # type: ignore[call-overload]

    if not all(isinstance(item, str) and is_digest(item) for item in items):
        raise ValueError("every item must be a digest")

    _require_strictly_increasing(items)


def _require_texts(value: object, _: Field) -> None:
    if not is_list(value):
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


def _require_results(value: object, _: Field) -> None:
    if not is_list(value):
        raise ValueError(f"not a list: {value!r}")

    for result in value:  # type: ignore[attr-defined]
        if not isinstance(result, Mapping) or not set(result) <= _RESULT_KEYS or "url" not in result:
            raise ValueError("a result needs a url and may have a raw_blob, nothing else")

        require_text(result["url"], _)

        if "raw_blob" in result:
            require_digest(result["raw_blob"], _)


# Which check each of the kinds of field this module is about gets.
LIST_CHECKS: dict[FieldKind, Callable[[object, Field], None]] = {
    FieldKind.DIGESTS: _require_digests,
    FieldKind.TEXTS: _require_texts,
    FieldKind.RESULTS: _require_results,
}

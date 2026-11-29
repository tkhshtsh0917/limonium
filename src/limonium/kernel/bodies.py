"""The bodies of the ops a kernel writes about a task's opening, its sources and its quotes."""

from __future__ import annotations

from collections.abc import Mapping

from ..contract import (
    CONTRACT_VERSION,
    UNICODE_VERSION,
    Anchor,
    CanonicalValue,
    Polarity,
    criteria_value,
)
from ..ports import Fetched
from .spec import TaskSpec


def opening_body(
    spec: TaskSpec, config_hash: str, extractor: str, components: Mapping[str, str]
) -> dict[str, CanonicalValue]:
    """Return the body of `TASK_OPENED`. The versions the kernel knows itself come after ``components``."""
    return {
        "question_text": spec.question_text,
        "config_hash": config_hash,
        "seed": spec.seed,
        "criteria": criteria_value(spec.criteria),
        "versions": {**components, "contract": CONTRACT_VERSION, "unicode": UNICODE_VERSION, "extractor": extractor},
    }


def fetched_body(fetched: Fetched, raw_blob: str, fetched_at: int) -> dict[str, CanonicalValue]:
    """Return the body of `SOURCE_FETCHED` for what a tool fetched."""
    return {
        "url": fetched.url,
        "site": fetched.site,
        "raw_blob": raw_blob,
        "http_status": fetched.http_status,
        "fetched_at": fetched_at,
        "wall_ms": fetched.wall_ms,
    }


def link_body(claim_id: str, anchor: Anchor, polarity: Polarity) -> dict[str, CanonicalValue]:
    """Return the body of `LINK_ANCHORED` for a quote that was found in a text."""
    span = anchor.span

    return {
        "claim_id": claim_id,
        "span": {"text_blob": span.text_blob, "start": span.start, "end": span.end},
        "polarity": polarity.value,
        "match": anchor.match.value,
        "n_candidates": anchor.n_candidates,
    }

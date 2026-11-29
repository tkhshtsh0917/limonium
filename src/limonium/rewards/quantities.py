"""The quantities a step is rewarded for, read off the state and the entries of the step."""

from __future__ import annotations

from collections.abc import Collection
from typing import cast

from ..contract import Entry, OpType, State, live_links
from ..gates import progress
from ..ports import BlobStore
from .terms import Labels


def standing_quantities(state: State, labels: Labels) -> dict[str, int]:
    """Return the quantities that a step is rewarded for moving: they are counted before and after it."""
    return {"progress": progress(state), "evidence": len(_quoted_evidence(state, labels.evidence))}


def _quoted_evidence(state: State, evidence: Collection[str]) -> set[str]:
    """Return the URLs of ``evidence`` that a claim still standing quotes from, in a text they still serve."""
    quoted: set[str] = set()

    for claim_id, claim in state.claims.items():
        if claim.retracted_at is None:
            for live in live_links(state, claim_id):
                quoted.update(_serving(state, live.link.span.text_blob).intersection(evidence))

    return quoted


def _serving(state: State, text_blob: str) -> set[str]:
    """Return every URL that serves ``text_blob`` now."""
    return {
        url
        for raw_blob in state.texts[text_blob]
        for url in state.raws[raw_blob]
        if raw_blob not in state.sources[url].dead
    }


def counted_quantities(state: State, entry: Entry, blobs: BlobStore, labels: Labels) -> dict[str, int]:
    """Return what ``entry`` adds to the counts of its step, given the state just before it."""
    op = entry.op

    if op.type is OpType.QUERY_ISSUED:
        return {"searches": 1, "repeated_searches": int(cast(str, op.body["query_id"]) in state.queries)}

    if op.type is OpType.STOP_VETOED:
        return {"vetoed_stops": 1}

    if op.type is OpType.ANSWER_COMMITTED and labels.grade is not None:
        return {"outcome": labels.grade(blobs.get(cast(str, op.body["answer_blob"])).decode("utf-8"))}

    return {}

"""Checking and recording the ops of evidence: what was fetched, extracted and found to have changed."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from ..ops import Entry, Op
from ..state import Source, State
from ..vocabulary import OpType
from .access import text_of
from .violations import LogInvariantError, Violation


def _check_source_fetched(state: State, op: Op) -> None:
    source = state.sources.get(text_of(op, "url"))

    if source is not None and source.site != text_of(op, "site"):
        raise LogInvariantError(Violation.SITE_CHANGED, f"{text_of(op, 'url')} belongs to the site {source.site!r}")


def _record_source_fetched(state: State, entry: Entry) -> None:
    url, raw_blob = text_of(entry.op, "url"), text_of(entry.op, "raw_blob")
    urls = state.raws.get(raw_blob, ())

    state.sources.setdefault(url, Source(site=text_of(entry.op, "site")))

    if url not in urls:
        state.raws[raw_blob] = (*urls, url)


def _check_text_extracted(state: State, op: Op) -> None:
    if text_of(op, "raw_blob") not in state.raws:
        raise LogInvariantError(Violation.UNKNOWN_BLOB, f"the raw blob {text_of(op, 'raw_blob')} was not fetched")


def _record_text_extracted(state: State, entry: Entry) -> None:
    raw_blob, text_blob = text_of(entry.op, "raw_blob"), text_of(entry.op, "text_blob")
    raw_blobs = state.texts.get(text_blob, ())

    if raw_blob not in raw_blobs:
        state.texts[text_blob] = (*raw_blobs, raw_blob)


def _check_source_invalidated(state: State, op: Op) -> None:
    url, old, new = text_of(op, "url"), text_of(op, "old_raw_blob"), text_of(op, "new_raw_blob")
    source = state.sources.get(url)

    if source is None:
        raise LogInvariantError(Violation.UNKNOWN_SOURCE, f"{url} was not fetched")

    if url not in state.raws.get(new, ()):
        raise LogInvariantError(Violation.UNKNOWN_BLOB, f"the raw blob {new} was not fetched from {url}")

    if url not in state.raws.get(old, ()) or old in source.dead:
        raise LogInvariantError(Violation.SOURCE_NOT_LIVE, f"{url} does not serve the raw blob {old}")


def _record_source_invalidated(state: State, entry: Entry) -> None:
    url, old, new = (text_of(entry.op, name) for name in ("url", "old_raw_blob", "new_raw_blob"))
    source = state.sources[url]
    dead = (set(source.dead) | {old}) - {new}

    state.sources[url] = replace(source, dead=tuple(sorted(dead)))


# Which function checks, and which records, each of the ops this module is about.
CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.SOURCE_FETCHED: _check_source_fetched,
    OpType.TEXT_EXTRACTED: _check_text_extracted,
    OpType.SOURCE_INVALIDATED: _check_source_invalidated,
}

RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.SOURCE_FETCHED: _record_source_fetched,
    OpType.TEXT_EXTRACTED: _record_text_extracted,
    OpType.SOURCE_INVALIDATED: _record_source_invalidated,
}

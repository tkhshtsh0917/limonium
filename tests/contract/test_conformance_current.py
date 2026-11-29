"""Conformance: the stored files are what the code writes today."""

from __future__ import annotations

import json

from broken_logs import BROKEN_LOGS
from conformance_setup import LOGS, REJECTED, expectation_of
from golden import CONFORMANCE, assert_stored, pretty_json
from stories import story

from limonium.contract import Entry, canonical_bytes, entry_line, vocabulary_document


def lines_of(entries: list[Entry]) -> str:
    return "".join(entry_line(entry).decode("utf-8") + "\n" for entry in entries)


def test_the_stored_vocabulary_is_current() -> None:
    document = json.loads(canonical_bytes(vocabulary_document()))

    assert_stored(CONFORMANCE / "vocabulary.json", pretty_json(document))


def test_the_stored_story_is_current() -> None:
    entries = story().entries

    assert_stored(LOGS / "story.jsonl", lines_of(entries))
    assert_stored(LOGS / "story.expected.json", pretty_json(expectation_of(entries)))


def test_the_stored_rejected_logs_are_current() -> None:
    index = {name: code.value for name, _, code in BROKEN_LOGS}

    for name, entries, _ in BROKEN_LOGS:
        assert_stored(REJECTED / f"{name}.jsonl", lines_of(entries()))

    assert_stored(REJECTED / "index.json", pretty_json(index))
    assert {path.stem for path in REJECTED.glob("*.jsonl")} == set(index)

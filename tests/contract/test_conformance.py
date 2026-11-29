"""Conformance data: stored logs and vectors that any implementation of the contract must agree with.

Two kinds of test live here. Some check that the stored files are what the builders in the tests
produce, so a change of the contract cannot slip by without the files changing. The others use only
the stored files, the way an implementation in another language would.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from broken_logs import BROKEN_LOGS
from golden import CONFORMANCE, assert_stored, pretty_json
from stories import story

from limonium.contract import (
    Entry,
    LogInvariantError,
    State,
    advance,
    begin,
    canonical_bytes,
    citable_claims,
    claim_standings,
    entry_line,
    fold,
    parse_entry_line,
    question_standings,
    state_hash,
    vocabulary_document,
)

LOGS = CONFORMANCE / "logs"
REJECTED = CONFORMANCE / "rejected"


def lines_of(entries: list[Entry]) -> str:
    return "".join(entry_line(entry).decode("utf-8") + "\n" for entry in entries)


def read_log(path: Path) -> list[Entry]:
    return [parse_entry_line(line) for line in path.read_bytes().splitlines()]


def expectation_of(entries: list[Entry]) -> dict[str, object]:
    """What a log establishes: the hash of the state after every entry, and the final standings."""
    state = begin(entries[0])
    hashes = [state_hash(state)]

    for entry in entries[1:]:
        advance(state, entry)
        hashes.append(state_hash(state))

    return {"state_hashes": hashes, **standings_of(state)}


def standings_of(state: State) -> dict[str, object]:
    claims: dict[str, dict[str, object]] = {}

    for claim_id, standing in claim_standings(state).items():
        claims[claim_id] = {"status": standing.status.value}

        if standing.tier is not None:
            claims[claim_id]["tier"] = standing.tier

    questions = {
        question_id: {
            "status": standing.status.value,
            "attempts": standing.attempts,
            "steps_without_progress": standing.steps_without_progress,
        }
        for question_id, standing in question_standings(state).items()
    }

    return {"claims": claims, "citable": sorted(citable_claims(state)), "questions": questions}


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


@pytest.mark.parametrize("path", sorted(LOGS.glob("*.jsonl")), ids=lambda path: path.stem)
def test_a_stored_log_establishes_what_is_expected_of_it(path: Path) -> None:
    expected = json.loads(path.with_suffix(".expected.json").read_text(encoding="utf-8"))

    assert expectation_of(read_log(path)) == expected


@pytest.mark.parametrize("path", sorted(REJECTED.glob("*.jsonl")), ids=lambda path: path.stem)
def test_a_stored_rejected_log_breaks_the_invariant_it_is_filed_under(path: Path) -> None:
    index = json.loads((REJECTED / "index.json").read_text(encoding="utf-8"))

    with pytest.raises(LogInvariantError) as error:
        fold(read_log(path))

    assert error.value.code.value == index[path.stem]


@pytest.mark.parametrize("path", sorted(REJECTED.glob("*.jsonl")), ids=lambda path: path.stem)
def test_a_stored_rejected_log_is_valid_up_to_its_last_entry(path: Path) -> None:
    entries = read_log(path)

    if len(entries) > 1:
        fold(entries[:-1])

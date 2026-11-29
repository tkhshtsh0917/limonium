"""Conformance: the stored logs establish, or break, what is filed with them."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conformance_setup import LOGS, REJECTED, expectation_of

from limonium.contract import Entry, LogInvariantError, fold, parse_entry_line


def read_log(path: Path) -> list[Entry]:
    return [parse_entry_line(line) for line in path.read_bytes().splitlines()]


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

"""Ops: a line that is not the byte form of a valid entry is rejected."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest
from op_examples import digest, example_op
from ops_setup import AT

from limonium.contract import Entry, OpType, OpValidationError, canonical_bytes, entry_line, parse_entry_line


def valid_line() -> bytes:
    return entry_line(Entry(seq=7, at=AT, op=example_op(OpType.SOURCE_FETCHED)))


def recoded(change: Callable[[dict[str, object]], None]) -> bytes:
    """A canonical line whose envelope was changed after encoding."""
    envelope = json.loads(valid_line())
    change(envelope)

    return canonical_bytes(envelope)


def members_reversed(line: bytes) -> bytes:
    """The same envelope without whitespace, with its members in the opposite order."""
    envelope = dict(reversed(list(json.loads(line).items())))

    return json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def set_member(name: str, value: object) -> Callable[[dict[str, object]], None]:
    def change(envelope: dict[str, object]) -> None:
        envelope[name] = value

    return change


def drop_member(name: str) -> Callable[[dict[str, object]], None]:
    def change(envelope: dict[str, object]) -> None:
        del envelope[name]

    return change


LINE_VIOLATIONS: list[tuple[str, Callable[[], bytes]]] = [
    ("bytes that are not UTF-8", lambda: b"\xff\xfe"),
    ("text that is not JSON", lambda: b"{not json"),
    ("array instead of an object", lambda: b"[]"),
    ("repeated member", lambda: valid_line()[:-1] + b',"v":0}'),
    ("float in the body", lambda: valid_line().replace(b'"wall_ms":120', b'"wall_ms":120.0')),
    ("exponent in the body", lambda: valid_line().replace(b'"wall_ms":120', b'"wall_ms":12e1')),
    ("insignificant whitespace", lambda: valid_line().replace(b'"seq":7', b'"seq": 7')),
    ("members out of order", lambda: members_reversed(valid_line())),
    ("another contract version", lambda: recoded(set_member("v", 1))),
    ("boolean contract version", lambda: recoded(set_member("v", False))),
    ("unknown op type", lambda: recoded(set_member("type", "SOURCE_IMAGINED"))),
    ("op type that is not a string", lambda: recoded(set_member("type", 5))),
    ("op_id of other content", lambda: recoded(set_member("op_id", digest("0")))),
    ("op_id not recomputed after a move", lambda: recoded(set_member("seq", 8))),
    ("missing member", lambda: recoded(drop_member("cause"))),
    ("extra member", lambda: recoded(set_member("note", "x"))),
    ("cause that is not a list", lambda: recoded(set_member("cause", digest("a")))),
    ("invalid op inside", lambda: recoded(set_member("actor", "kernel"))),
]


@pytest.mark.parametrize("build", [build for _, build in LINE_VIOLATIONS], ids=[name for name, _ in LINE_VIOLATIONS])
def test_a_line_that_is_not_the_byte_form_of_a_valid_entry_is_rejected(build: Callable[[], bytes]) -> None:
    with pytest.raises(OpValidationError):
        parse_entry_line(build())

"""Ops: every type has an example, and a valid entry survives its byte form."""

from __future__ import annotations

import json

import pytest
from op_examples import EXAMPLES, example_op
from ops_setup import AT

from limonium.contract import Entry, OpType, entry_line, parse_entry_line, spec_of


def test_every_op_type_has_an_example() -> None:
    assert set(EXAMPLES) == set(OpType)


@pytest.mark.parametrize("op_type", list(OpType))
def test_identity_fields_are_required_fields_of_the_op(op_type: OpType) -> None:
    spec = spec_of(op_type)
    required = {field.name for field in spec.fields if field.required}

    assert set(spec.identity or ()) <= required


@pytest.mark.parametrize("op_type", list(OpType))
def test_a_valid_entry_survives_its_byte_form(op_type: OpType) -> None:
    entry = Entry(seq=7, at=AT, op=example_op(op_type))

    line = entry_line(entry)
    parsed = parse_entry_line(line)

    assert parsed == entry
    assert entry_line(parsed) == line
    assert json.loads(line)["op_id"] == entry.op_id

"""Ops: a model call may state its purpose, and a call of a helper must."""

from __future__ import annotations

import pytest
from op_examples import op_with

from limonium.contract import OpType, OpValidationError

LONGEST = "a" * 64


@pytest.mark.parametrize("purpose", ["notes", "advice.stop", "score.queries_2.v1", LONGEST])
def test_a_purpose_is_lowercase_names_joined_by_dots(purpose: str) -> None:
    assert op_with(OpType.MODEL_CALLED, role="helper", purpose=purpose).body["purpose"] == purpose


@pytest.mark.parametrize(
    "purpose",
    ["Advice", "advice stop", "advice..stop", ".stop", "advice.", "2nd.try", "advice-stop", "助言", LONGEST + "a"],
)
def test_a_purpose_written_another_way_is_rejected(purpose: str) -> None:
    with pytest.raises(OpValidationError):
        op_with(OpType.MODEL_CALLED, role="helper", purpose=purpose)


def test_a_call_of_a_helper_states_its_purpose() -> None:
    with pytest.raises(OpValidationError):
        op_with(OpType.MODEL_CALLED, role="helper")


@pytest.mark.parametrize("role", ["policy", "judge", "extractor"])
def test_any_other_call_may_state_a_purpose_or_none(role: str) -> None:
    assert "purpose" not in op_with(OpType.MODEL_CALLED, role=role).body
    assert op_with(OpType.MODEL_CALLED, role=role, purpose="draft.answer").body["purpose"] == "draft.answer"


def test_a_role_outside_the_vocabulary_is_rejected() -> None:
    with pytest.raises(OpValidationError):
        op_with(OpType.MODEL_CALLED, role="adviser", purpose="advice.stop")

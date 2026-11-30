"""The rules on the purpose of a model call: how a purpose is written, and which calls must state one."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import TYPE_CHECKING

from .errors import OpValidationError

if TYPE_CHECKING:
    from .model import Op

MAX_PURPOSE_LENGTH = 64

# Names in lowercase, joined by dots, as in ``advice.stop``.
_DOTTED_NAME = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*")
_HELPER = "helper"


def _purpose_is_a_dotted_name(op: Op) -> None:
    purpose = op.body.get("purpose")

    if purpose is None:
        return

    # The field kind has already established that the purpose is a string.
    written_well = _DOTTED_NAME.fullmatch(str(purpose)) is not None

    if not written_well or len(str(purpose)) > MAX_PURPOSE_LENGTH:
        raise OpValidationError(
            f"{op.type}: a purpose is lowercase names joined by dots, at most {MAX_PURPOSE_LENGTH} characters long"
        )


def _helper_states_its_purpose(op: Op) -> None:
    if op.body["role"] == _HELPER and "purpose" not in op.body:
        raise OpValidationError(f"{op.type}: a call of a helper states its purpose")


PURPOSE_RULES: dict[str, Callable[[Op], None]] = {
    "purpose_is_a_dotted_name": _purpose_is_a_dotted_name,
    "helper_states_its_purpose": _helper_states_its_purpose,
}

"""Helpers shared by the tests of the kernel and the episode."""

from __future__ import annotations

import json
from typing import Any

from limonium.contract import Op, canonical_bytes


def fields(op: Op) -> dict[str, Any]:
    """The body of ``op`` as plain data, for comparing with what a test expects."""
    body: dict[str, Any] = json.loads(canonical_bytes(op.body))

    return body

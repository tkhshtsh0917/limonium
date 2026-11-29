"""The conformance data: where it is stored, and how a test compares with it or refreshes it."""

from __future__ import annotations

import json
import os
from pathlib import Path

CONFORMANCE = Path(__file__).parents[2] / "conformance" / "v0"

# Set to 1 to store what the tests generate instead of comparing with what is stored.
_UPDATE = os.environ.get("LIMONIUM_UPDATE_CONFORMANCE") == "1"


def pretty_json(value: object) -> str:
    """The text form in which conformance data is stored."""
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def assert_stored(path: Path, content: str) -> None:
    """Check that ``path`` holds ``content``; when an update was asked for, store it first."""
    if _UPDATE:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    assert path.exists(), f"{path.name} is missing; see conformance/v0/README.md"
    assert path.read_text(encoding="utf-8") == content, f"{path.name} is out of date; see conformance/v0/README.md"

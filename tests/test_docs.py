"""The documentation site: every example that shows what it prints runs and prints it, in the order of the pages.

The pages that continue the quickstart run in its names. A block of Python whose next block is not
the text it prints, such as one that needs a server or a bucket, is not run.
"""

from __future__ import annotations

import io
import re
from contextlib import redirect_stdout
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[1] / "docs"
QUICKSTART = "getting-started/quickstart.md"
CONTINUING = ["guides/on-disk.md", "guides/object-storage.md"]
FENCE = re.compile(r"```(\w+)\n(.*?)```", re.DOTALL)


def shown(page: str) -> list[tuple[str, str]]:
    """Every block of Python on ``page`` that the next block shows the output of, with that output."""
    blocks = FENCE.findall((DOCS / page).read_text(encoding="utf-8"))

    return [
        (code, out)
        for (kind, code), (then, out) in zip(blocks, blocks[1:], strict=False)
        if (kind, then) == ("python", "text")
    ]


def printed(code: str, names: dict[str, object], page: str) -> str:
    """Run ``code`` in ``names`` and return what it printed."""
    out = io.StringIO()

    with redirect_stdout(out):
        exec(compile(code, page, "exec"), names)

    return out.getvalue()


def quickstarted() -> dict[str, object]:
    """The names the quickstart leaves behind, as a reader who runs it has them."""
    names: dict[str, object] = {"__name__": "docs"}

    for code, _ in shown(QUICKSTART):
        printed(code, names, QUICKSTART)

    return names


def test_the_quickstart_prints_what_it_shows() -> None:
    names: dict[str, object] = {"__name__": "docs"}

    for code, out in shown(QUICKSTART):
        assert printed(code, names, QUICKSTART) == out


@pytest.mark.parametrize("page", CONTINUING)
def test_a_page_that_continues_the_quickstart_prints_what_it_shows(page: str) -> None:
    names = quickstarted()

    assert shown(page)

    for code, out in shown(page):
        assert printed(code, names, page) == out

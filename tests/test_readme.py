"""The README: the example it shows runs, and what it names is there."""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
USAGE = README.split("\n## Usage\n")[1].split("\n## ")[0]
ON_DISK = README.split("\n## Keeping a task on disk\n")[1].split("\n## ")[0]


def block(language: str, section: str = USAGE) -> str:
    """The one block of ``language`` that ``section`` shows."""
    (shown,) = re.findall(rf"```{language}\n(.*?)```", section, re.DOTALL)

    return str(shown)


def test_the_example_prints_what_the_readme_shows(capsys: pytest.CaptureFixture[str]) -> None:
    exec(compile(block("python"), "README.md", "exec"), {"__name__": "readme"})

    assert capsys.readouterr().out == block("text")


def test_the_example_on_disk_goes_on_from_the_first_and_prints_what_the_readme_shows(
    capsys: pytest.CaptureFixture[str],
) -> None:
    names = {"__name__": "readme"}
    exec(compile(block("python"), "README.md", "exec"), names)
    capsys.readouterr()
    exec(compile(block("python", ON_DISK), "README.md", "exec"), names)

    assert capsys.readouterr().out == block("text", ON_DISK)


def test_every_module_the_usage_names_can_be_imported() -> None:
    named = set(re.findall(r"`(limonium\.[a-z_.]+)`", USAGE))

    assert named == {
        "limonium.accounting",
        "limonium.corpus",
        "limonium.episode",
        "limonium.llama",
        "limonium.local",
        "limonium.render",
        "limonium.replay",
        "limonium.rewards",
        "limonium.trajectory",
    }
    assert all(importlib.import_module(name) for name in named)

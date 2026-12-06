"""The README: the examples it shows run and print what it shows, and what it names is there."""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")


def section(heading: str) -> str:
    """The text under ``heading``, up to the next heading of the second or third level."""
    return re.split(r"\n#{2,3} ", README.split(f"\n{heading}\n")[1])[0]


USAGE = section("### Carry a task out")
ON_DISK = section("### Keep it on disk, and go on after a stop")
PARTS = section("## What is in it")


def block(language: str, text: str = USAGE) -> str:
    """The one block of ``language`` that ``text`` shows."""
    (shown,) = re.findall(rf"```{language}\n(.*?)```", text, re.DOTALL)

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


def test_every_package_the_readme_names_can_be_imported() -> None:
    modules = set(re.findall(r"`(limonium\.[a-z0-9_.]+)`", PARTS))

    assert {"limonium.contract", "limonium.episode", "limonium.local", "limonium.s3"} <= modules
    assert all(importlib.import_module(name) for name in modules)

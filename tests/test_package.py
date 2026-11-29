"""Package metadata and the public import surface."""

from __future__ import annotations

import tomllib
from pathlib import Path

import limonium

ROOT = Path(__file__).resolve().parents[1]


def test_exported_version_matches_the_project_metadata() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    assert limonium.__version__ == project["version"]


def test_every_public_name_is_importable() -> None:
    assert all(hasattr(limonium, name) for name in limonium.__all__)
    assert sorted(limonium.__all__) == limonium.__all__


def test_typing_marker_is_shipped_with_the_package() -> None:
    assert (Path(limonium.__file__).parent / "py.typed").is_file()

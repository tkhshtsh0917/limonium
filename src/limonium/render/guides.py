"""Which guide a renderer puts at the head of a context: the standard one, another one, or none.

A renderer that shows another guide than the standard one says so in its name, which a task records
when it is opened. So a log tells which guide its contexts began with.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

from ..contract import QuoteLimits
from ..kernel import quote_limits_of
from ..ports import TaskView
from .guide import guide

_NAME = re.compile(r"[a-z0-9][a-z0-9._@-]*")


class Guide(Protocol):
    """What a model is told about writing output, for a task whose quotes must respect given limits."""

    @property
    def name(self) -> str:
        """The guide's name, as in ``standard``. Renderers put it in their names."""
        ...

    def text(self, limits: QuoteLimits) -> str:
        """Return the guide for a task whose quotes must respect ``limits``. An empty text shows no guide."""
        ...


@dataclass(frozen=True, slots=True)
class TextGuide:
    """A guide given as text. ``{min_characters}`` and ``{max_characters}`` in it are filled in from the limits.

    Raises:
        ValueError: if ``name`` is not lower-case letters, digits, dots, at signs, underscores and
            hyphens, starting with a letter or digit.
    """

    name: str
    template: str

    def __post_init__(self) -> None:
        if not _NAME.fullmatch(self.name):
            raise ValueError(f"a guide cannot be named {self.name!r}")

    def text(self, limits: QuoteLimits) -> str:
        """Return the template with the limits filled in. Other braces stay as they are."""
        return self.template.replace("{min_characters}", str(limits.min_characters)).replace(
            "{max_characters}", str(limits.max_characters)
        )


@dataclass(frozen=True, slots=True)
class _StandardGuide:
    name: str = "standard"

    def text(self, limits: QuoteLimits) -> str:
        return guide(limits)


STANDARD_GUIDE: Guide = _StandardGuide()
NO_GUIDE: Guide = TextGuide("none", "")


def guided_name(name: str, shown: Guide, usual: Guide = STANDARD_GUIDE) -> str:
    """Return the name of a renderer called ``name`` that shows the guide ``shown`` instead of its ``usual`` one."""
    return name if shown is usual else f"{name}+guide:{shown.name}"


def head(shown: Guide, view: TaskView) -> str:
    """Return the head of a context: the guide, if it has any text, and the question of the task."""
    text = shown.text(quote_limits_of(view.state, view.blobs))
    lead = f"{text}\n" if text else ""

    return f"{lead}Question: {view.state.opening.question_text}\n"

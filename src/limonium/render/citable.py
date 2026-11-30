"""The claims an answer may cite, as one line for the renderers that do not show the claims of a task."""

from __future__ import annotations

from ..contract import citable_claims
from ..ports import TaskView
from ..symbols import Symbols


def citable_line(view: TaskView) -> str:
    """Return a line that names the claims that can be cited now, in the order they were noted.

    The line holds their symbols only, written as ``cites`` takes them. Which claims can be cited
    changes as a task goes on, and only the task knows; what each claim says is left to whatever
    else the renderer shows.
    """
    names = Symbols.of(view.state).names()
    citable = citable_claims(view.state)
    symbols = [names[claim] for claim in view.state.claims if claim in citable]

    return f"\nClaims that can be cited now: {' '.join(symbols) or 'none'}\n"

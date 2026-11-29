"""How a ledger is set up: what it counts with, how it chooses quotes and when it rewrites."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ...ports import TokenCounter
from ..settled import Rewrite


class Selection(StrEnum):
    """How the quotes to show are chosen when not all of them fit."""

    GREEDY = "greedy"
    RANKED = "ranked"


@dataclass(frozen=True, slots=True)
class Setup:
    """How a ledger was set up: what it counts with, how it chooses quotes, when it rewrites, and its name."""

    counter: TokenCounter
    selection: Selection
    rewrite: Rewrite
    uncached_price: int
    name: str

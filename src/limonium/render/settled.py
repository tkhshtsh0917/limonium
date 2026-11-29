"""Deciding when to rewrite the settled part of a context.

The settled part comes early in the context and grows by appending, so that a model provider can
read it from its cache. Over time it carries text that a rewrite would remove. Carrying that text
costs a little at every step; rewriting costs a lot once, because everything from the first change
on is new input. The break-even rule rewrites when what was paid for carrying has reached what the
rewrite costs.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from os.path import commonprefix

from ..ports import TokenCounter


class Rewrite(StrEnum):
    """When to rewrite the settled part, apart from the times it must be rewritten to stay true."""

    NEVER = "never"
    ALWAYS = "always"
    BREAK_EVEN = "break_even"


@dataclass(frozen=True, slots=True)
class Carried:
    """The settled part as it would be carried on.

    `before` is what the last context showed, `appended` what was settled since, and `paid` the
    tokens that carrying has cost since the last rewrite.
    """

    before: str
    appended: str
    paid: int


@dataclass(frozen=True, slots=True)
class Settled:
    """The settled part to show, what carrying has cost so far, and whether it is the compact form."""

    text: str
    paid: int
    compacted: bool


def settle(
    carried: Carried | None, compact: str, policy: Rewrite, uncached_price: int, counter: TokenCounter
) -> Settled:
    """Choose between carrying the settled part on and rewriting it in its compact form.

    ``carried`` is None when the part cannot be carried on. Carrying costs, at every step, the
    tokens a rewrite would remove. A rewrite costs, once, the tokens it turns from cached into new
    input: those after the first change, less what is appended now and would be new input anyway.
    """
    if carried is None or policy is Rewrite.ALWAYS:
        return Settled(compact, 0, compacted=True)

    text = carried.before + carried.appended
    owed = carried.paid + max(counter.count(text) - counter.count(compact), 0)

    if policy is Rewrite.BREAK_EVEN and owed > 0:
        kept = len(commonprefix([carried.before, compact]))
        turned = counter.count(compact[kept:]) - counter.count(carried.appended)

        if owed >= (uncached_price - 1) * turned:
            return Settled(compact, 0, compacted=True)

    return Settled(text, owed, compacted=False)

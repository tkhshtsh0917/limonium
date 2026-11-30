"""What tokens are charged, and the bill of a task: each call of a model with what it cost."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Prices:
    """What a token costs, in units of reading one token from the cache."""

    uncached: int = 10
    output: int = 40

    def cost_of_call(self, step: int, cached: int, uncached: int, produced: int) -> CallCost:
        """Return the cost of a call from its tokens: read from the cache, new input, and produced."""
        cost = cached + uncached * self.uncached + produced * self.output

        return CallCost(step=step, cached_tokens=cached, uncached_tokens=uncached, output_tokens=produced, cost=cost)


@dataclass(frozen=True, slots=True)
class CallCost:
    """The cost of one call of a model."""

    step: int
    cached_tokens: int
    uncached_tokens: int
    output_tokens: int
    cost: int


@dataclass(frozen=True, slots=True)
class Usage:
    """What a log shows was spent.

    `calls` holds the calls of the policy model in order, and `helpers` the calls of every other
    model, such as advisers. `wall_ms` adds up the durations that ops measured. The `reported`
    counts are what the model's provider said, kept for reference only.
    """

    calls: tuple[CallCost, ...]
    searches: int
    fetches: int
    rejections: int
    wall_ms: int
    reported_tokens_in: int
    reported_tokens_out: int
    helpers: tuple[CallCost, ...] = ()

    @property
    def cost(self) -> int:
        """The cost of the calls of the policy model together."""
        return sum(call.cost for call in self.calls)

    @property
    def total_cost(self) -> int:
        """The cost of every call, of the policy model and of the others."""
        return self.cost + sum(call.cost for call in self.helpers)


DEFAULT_PRICES = Prices()

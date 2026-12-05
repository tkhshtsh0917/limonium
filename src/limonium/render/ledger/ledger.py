"""The renderer `ledger@2`, put together from its parts."""

from __future__ import annotations

from ...accounting import DEFAULT_PRICES, ByteEstimate, Prices
from ...ports import Rendered, TaskView, TokenCounter
from ..guides import STANDARD_GUIDE, Guide, guided_name, head
from ..history import PastOutput, versioned
from ..settled import Rewrite
from .conclusions import settled_part
from .last_step import last_step
from .scene import Scene
from .setup import Selection, Setup
from .working import working_part

# How much of the budget the documents of the last step and the quotes may take. Provisional: not measured.
_OBSERVATION_PERCENT = 40
_QUOTES_PERCENT = 20


class Ledger:
    """Shows the state of a task: what is settled, what is open, what was tried, and the last step."""

    def __init__(
        self,
        counter: TokenCounter | None = None,
        selection: Selection = Selection.GREEDY,
        rewrite: Rewrite = Rewrite.BREAK_EVEN,
        prices: Prices = DEFAULT_PRICES,
        guide: Guide = STANDARD_GUIDE,
        past: PastOutput = PastOutput.OUTSIDE_THINKING,
    ) -> None:
        counter = counter or ByteEstimate()
        self._guide, self._past = guide, past
        self.name = guided_name(
            f"{versioned('ledger', 1, past)}+{selection.value}+{rewrite.value}+rho{prices.uncached}+{counter.name}",
            guide,
        )
        self._setup = Setup(counter, selection, rewrite, prices.uncached, self.name)

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the state of ``view`` as a context that aims at ``budget`` tokens.

        Quotes, the documents of the last step and the settled part give way to the budget. Questions,
        claims and what the model wrote do not, so a context can exceed a budget that is too small.
        """
        setup, scene = self._setup, Scene.of(view)
        closed = scene.closed_questions()
        concluded = {claim for question in closed for claim in scene.closing_claims(question)}
        start = head(self._guide, view)
        working = working_part(setup, scene, concluded, budget * _QUOTES_PERCENT // 100)
        last = last_step(setup.counter, scene, budget * _OBSERVATION_PERCENT // 100, self._past)

        def fits(settled: str) -> bool:
            return setup.counter.count(start + settled + working + last) <= budget

        settled, memo = settled_part(setup, scene, closed, fits)
        text = start + settled + working + last

        return Rendered(text, setup.counter.count(text), memo)

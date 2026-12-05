"""The renderer `append_only@3`: the plain baseline that other renderers are compared with.

The context is the guide, the question with its parts, and then everything that happened, step by
step: what the model wrote and what came back. Nothing is rearranged or summarized, so each context
starts with the one before it. When the budget is exceeded, the oldest steps are left out. When the
last step alone exceeds it, the documents of that step are cut down, and only they.

What the model wrote is shown without its thinking. Shown as it was written, the renderer is `append_only@2`.
"""

from __future__ import annotations

from collections.abc import Iterator

from ..accounting import ByteEstimate
from ..ports import Rendered, TaskView, TokenCounter
from ..symbols import Symbols
from .fitting import fitted, searched_words
from .guides import STANDARD_GUIDE, Guide, guided_name, head
from .history import PastOutput, step_lines, versioned
from .parts import parts_lines
from .terms import words_of


class AppendOnly:
    """Shows the whole history in the order it happened, dropping the oldest steps and then cutting documents when it must."""

    def __init__(
        self,
        counter: TokenCounter | None = None,
        guide: Guide = STANDARD_GUIDE,
        past: PastOutput = PastOutput.OUTSIDE_THINKING,
    ) -> None:
        self._counter = counter or ByteEstimate()
        self._guide, self._past = guide, past
        self.name = guided_name(f"{versioned('append_only', 2, past)}+{self._counter.name}", guide)

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the history of ``view`` within ``budget`` tokens, if leaving out and cutting down can reach it."""
        start = head(self._guide, view) + parts_lines(view)
        steps = list(_steps(view, self._past))
        omitted = 0

        while len(steps) > 1 and self._counter.count(_join(start, omitted, steps)) > budget:
            steps.pop(0)
            omitted += 1

        text = _join(start, omitted, steps)

        if steps and self._counter.count(text) > budget:
            room = budget - self._counter.count(_join(start, omitted, []))
            text = _join(start, omitted, [_cut_down(view, room, self._counter, self._past)])

        return Rendered(text, self._counter.count(text))


def _join(head: str, omitted: int, steps: list[str]) -> str:
    note = [f"\n({omitted} earlier steps are not shown.)\n"] if omitted else []

    return "".join([head, *note, *steps])


def _cut_down(view: TaskView, room: int, counter: TokenCounter, past: PastOutput) -> str:
    """Return the last step with its documents cut down to ``room`` tokens, around the words it searched for."""
    step = view.entries[-1].op.step
    last = [entry for entry in view.entries if entry.op.step == step]
    asked = words_of(question.text for question in view.state.questions.values())
    names = Symbols.of(view.state).names()

    return fitted(
        last, view, names, searched_words(last) or asked, room, counter, lambda lines: _block(step, lines), past
    )


def _steps(view: TaskView, past: PastOutput) -> Iterator[str]:
    """Yield, for every step that has taken place, what the model wrote and what followed."""
    names = Symbols.of(view.state).names()
    lines: list[str] = []
    step = 0

    for entry in view.entries:
        if entry.op.step != step:
            if lines:
                yield _block(step, lines)

            step, lines = entry.op.step, []

        if step > 0:
            lines.extend(step_lines(entry, view, names, past=past))

    if lines:
        yield _block(step, lines)


def _block(step: int, lines: list[str]) -> str:
    return f"\n--- Step {step} ---\n" + "\n".join(lines) + "\n"

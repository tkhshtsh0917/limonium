"""The renderer `evolving_report@1`: the model rewrites a report of what it found in every step.

The context is the guide, the question with its parts, the latest report the model wrote, the
numbers of the claims that can be cited, and the last step. Everything else before the last step is
gone, except what the model kept in its report. The report stands in the model's output as
``<report>`` and is not an element the parser reads: it proposes nothing and is never rejected.

What the model wrote in the last step is shown without its thinking. Shown as it was written, the
renderer is `evolving_report@0`.
"""

from __future__ import annotations

import re
from typing import cast

from ..accounting import ByteEstimate
from ..calls import is_policy_call
from ..contract import QuoteLimits
from ..parse import outside_thinking
from ..ports import Rendered, TaskView, TokenCounter
from .citable import citable_line
from .guide import guide
from .guides import Guide, guided_name, head
from .history import PastOutput, versioned
from .ledger.last_step import last_step
from .ledger.scene import Scene, section
from .parts import parts_lines

_REPORT = re.compile(r"<report>(.*?)</report\s*>", re.DOTALL)
_ASKED = """
In every step, also write <report>REPORT</report>, in plain text without other elements: what you
have found out about the question so far, with the number of the claim that records each finding,
and what is still open. Each report replaces the one before it. In the next step you see only your
latest report, the numbers of the claims you can cite, and your last step, so keep in the report
everything else you will need.
"""


class _ReportGuide:
    name = "report"

    def text(self, limits: QuoteLimits) -> str:
        return guide(limits) + _ASKED


REPORT_GUIDE: Guide = _ReportGuide()


class EvolvingReport:
    """Shows the question, the model's latest report, the citable claims, and its last step."""

    def __init__(
        self,
        counter: TokenCounter | None = None,
        guide: Guide = REPORT_GUIDE,
        past: PastOutput = PastOutput.OUTSIDE_THINKING,
    ) -> None:
        self._counter = counter or ByteEstimate()
        self._guide, self._past = guide, past
        self.name = guided_name(f"{versioned('evolving_report', 0, past)}+{self._counter.name}", guide, REPORT_GUIDE)

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the context of ``view``. Only the documents of the last step give way to ``budget``."""
        report = latest_report(view)
        start = head(self._guide, view) + parts_lines(view)
        kept = section("Report", ["(no report yet)" if report is None else report]) + citable_line(view)
        allowance = max(budget - self._counter.count(start + kept), 0)
        text = start + kept + last_step(self._counter, Scene.of(view), allowance, self._past)

        return Rendered(text, self._counter.count(text))


def latest_report(view: TaskView) -> str | None:
    """Return the last report the model wrote outside its thinking, or None if it never wrote one."""
    for entry in reversed(view.entries):
        if is_policy_call(entry):
            output = view.blobs.get(cast(str, entry.op.body["output_blob"])).decode("utf-8")
            reports = _REPORT.findall(outside_thinking(output))

            if reports:
                return str(reports[-1]).strip()

    return None

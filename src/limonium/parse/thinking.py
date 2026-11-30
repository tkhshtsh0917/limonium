"""Thinking in a model's output: what the parser sets aside, and the rest of the output without it."""

from __future__ import annotations

import re

# Thinking runs to where it is closed, or to the end of an output that was cut off before that.
THINKING = re.compile(r"<think>.*?(?:</think\s*>|\Z)", re.DOTALL)


def outside_thinking(output: str) -> str:
    """Return ``output`` without its thinking, as the parser sees it."""
    return THINKING.sub("", output)

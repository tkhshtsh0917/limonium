"""The chat template of the server: a context given as the user's turn, and the opening of the model's turn."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .transport import Transport

# Where the model's turn starts in templates of the ChatML family, as Qwen's.
CHATML_TURN = "<|im_start|>assistant\n"

_MARK = "\x00context\x00"


class Thinking(StrEnum):
    """Whether the template lets the model think before it answers."""

    ON = "on"
    OFF = "off"


@dataclass(frozen=True, slots=True)
class ChatTemplate:
    """The server's template, applied to a context given as the user's turn.

    `opened` is what the template writes of the model's own turn after ``turn_start``, such as
    ``<think>\\n``. The model continues from there, so the opening belongs in front of what it writes.
    """

    transport: Transport
    thinking: Thinking
    opened: str

    @classmethod
    def of(cls, transport: Transport, thinking: Thinking, turn_start: str = CHATML_TURN) -> ChatTemplate:
        """Ask the server how its template wraps a context, and find the opening of the model's turn.

        Raises:
            ServerError: if the server cannot apply its template.
            ValueError: if the template does not show the context once, or no ``turn_start`` follows it.
        """
        wrapped = _apply(transport, thinking, _MARK)

        if wrapped.count(_MARK) != 1 or turn_start not in wrapped.split(_MARK)[1]:
            raise ValueError(f"the template does not show the context once followed by {turn_start!r}")

        return cls(transport, thinking, wrapped.split(_MARK)[1].split(turn_start, 1)[1])

    def wrap(self, context: str) -> str:
        """Return the text the model is given for ``context``, as the server's template builds it."""
        return _apply(self.transport, self.thinking, context)


def _apply(transport: Transport, thinking: Thinking, context: str) -> str:
    body = {
        "messages": [{"role": "user", "content": context}],
        "chat_template_kwargs": {"enable_thinking": thinking is Thinking.ON},
    }

    return str(transport.post("/apply-template", body)["prompt"])

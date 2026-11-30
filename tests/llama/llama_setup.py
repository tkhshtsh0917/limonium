"""A server that answers as llama-server does, with outputs given in advance: shared by the tests of the policy."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

PREFIX = "<|im_start|>user\n"
SUFFIX = {
    True: "<|im_end|>\n<|im_start|>assistant\n<think>\n",
    False: "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
}


class FakeServer:
    """Applies a ChatML template the way Qwen's does, and answers completions with the outputs it was given.

    Each completion reports ``evaluated`` tokens of input, of which ``computed`` were computed anew.
    """

    def __init__(self, outputs: Iterable[str] = (), evaluated: int = 120, computed: int = 20) -> None:
        self._outputs = iter(outputs)
        self.evaluated, self.computed = evaluated, computed
        self.requests: list[tuple[str, dict[str, Any]]] = []

    def post(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        self.requests.append((path, dict(body)))

        if path == "/apply-template":
            thinking = body["chat_template_kwargs"]["enable_thinking"]
            # The template strips the white space around what it is given.
            return {"prompt": PREFIX + body["messages"][0]["content"].strip() + SUFFIX[thinking]}

        content = next(self._outputs)

        return {
            "content": content,
            "tokens_evaluated": self.evaluated,
            "tokens_predicted": len(content.split()),
            "timings": {"prompt_n": self.computed},
        }

    def completions(self) -> list[dict[str, Any]]:
        """Return the bodies of the completions that were asked for, in order."""
        return [body for path, body in self.requests if path == "/completion"]

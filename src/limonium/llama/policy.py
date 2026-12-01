"""The policy: a context goes to the server, and what the model wrote comes back as a completion."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..clocks import SystemClock
from ..contract import CanonicalValue
from ..episode import Completion
from ..ports import Clock
from .template import ChatTemplate
from .transport import ServerError


class ServerPolicy:
    """Continues a context with the model behind the server, as the user's turn of a chat.

    `sampling` holds the settings of llama.cpp's `/completion`, such as ``temperature`` and
    ``top_p``. `model` is the name the log records; it should tell the weights and their version
    apart. `slot` pins the requests to one slot of the server, so that its cache serves one task.
    `stop` holds strings at which the server ends the output; the string itself is not part of it.
    """

    def __init__(
        self,
        template: ChatTemplate,
        model: str,
        sampling: Mapping[str, float],
        seed: int = 42,
        max_output: int = 2048,
        slot: int | None = None,
        clock: Clock | None = None,
        stop: Sequence[str] = (),
    ) -> None:
        self._template, self._model, self._seed = template, model, seed
        self._request: dict[str, Any] = {**sampling, "seed": seed, "n_predict": max_output, "cache_prompt": True}
        self._clock = clock or SystemClock()

        if slot is not None:
            self._request["id_slot"] = slot

        if stop:
            self._request["stop"] = list(stop)

        self.params: dict[str, CanonicalValue] = {
            **{f"{name}_milli": round(value * 1000) for name, value in sorted(sampling.items())},
            "seed": seed,
            "n_predict": max_output,
            "template": "chat",
            "thinking": template.thinking.value,
            "opened": template.opened,
        }

        if stop:
            # Only a policy that stops at strings says so, so that the settings of one without stay as they were.
            self.params["stop"] = list(stop)

        self.last_answer: dict[str, Any] | None = None

    def __call__(self, context: str) -> Completion:
        """Return what the model wrote for ``context``, with the opening of its turn in front.

        Raises:
            ServerError: if the server cannot be asked, or its answer lacks the content or the counts.
        """
        prompt = self._template.wrap(context)
        started = self._clock.now_ms()
        answer = self._template.transport.post("/completion", {**self._request, "prompt": prompt})
        wall_ms = self._clock.now_ms() - started
        self.last_answer = answer

        try:
            content, evaluated = str(answer["content"]), int(answer["tokens_evaluated"])
            computed, produced = int(answer["timings"]["prompt_n"]), int(answer["tokens_predicted"])
        except (KeyError, TypeError, ValueError) as error:
            raise ServerError(f"/completion answered without the content and the counts of tokens: {error}") from error

        return Completion(
            text=self._template.opened + content,
            model=self._model,
            tokens_in=evaluated,
            # What the server did not compute anew, it read from its cache.
            tokens_cached=max(evaluated - computed, 0),
            tokens_out=produced,
            wall_ms=wall_ms,
            params=self.params,
        )

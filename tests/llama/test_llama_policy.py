"""The policy: the opening of the model's turn, the counts of tokens, and the settings that are recorded."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest
from llama_setup import PREFIX, SUFFIX, FakeServer

from limonium import ManualClock
from limonium.llama import ChatTemplate, ServerError, ServerPolicy, Thinking

CARD = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 1.5}


@pytest.mark.parametrize(
    ("thinking", "opened"), [(Thinking.ON, "<think>\n"), (Thinking.OFF, "<think>\n\n</think>\n\n")]
)
def test_the_opening_that_the_template_writes_is_put_back_in_front_of_the_output(
    thinking: Thinking, opened: str
) -> None:
    server = FakeServer(["thinking…</think>\n<search>Acme</search>"])
    template = ChatTemplate.of(server, thinking)
    completion = ServerPolicy(template, "model@1", CARD)("  Question: who?\n")

    assert template.opened == opened
    assert completion.text == opened + "thinking…</think>\n<search>Acme</search>"
    assert server.completions()[0]["prompt"] == PREFIX + "Question: who?" + SUFFIX[thinking is Thinking.ON]


def test_the_counts_come_from_the_server_and_what_it_did_not_compute_was_read_from_its_cache() -> None:
    server = FakeServer(["one two three"], evaluated=120, computed=20)
    completion = ServerPolicy(ChatTemplate.of(server, Thinking.OFF), "model@1", CARD, clock=ManualClock())("context")

    assert (completion.tokens_in, completion.tokens_cached, completion.tokens_out) == (120, 100, 3)
    assert completion.model == "model@1" and completion.wall_ms == 0


def test_more_computed_than_evaluated_reads_nothing_from_the_cache() -> None:
    server = FakeServer(["x"], evaluated=10, computed=12)

    assert ServerPolicy(ChatTemplate.of(server, Thinking.OFF), "m", CARD)("c").tokens_cached == 0


def test_the_request_carries_the_settings_the_seed_the_limit_and_the_slot() -> None:
    server = FakeServer(["x", "y"])
    template = ChatTemplate.of(server, Thinking.OFF)

    ServerPolicy(template, "m", CARD, seed=7, max_output=64, slot=2)("c")
    ServerPolicy(template, "m", CARD)("c")
    pinned, free = server.completions()

    assert {**CARD, "seed": 7, "n_predict": 64, "cache_prompt": True, "id_slot": 2}.items() <= pinned.items()
    assert "id_slot" not in free


def test_strings_to_stop_at_go_to_the_server_and_on_record_and_only_when_there_are_any() -> None:
    server = FakeServer(["x", "y"])
    template = ChatTemplate.of(server, Thinking.OFF)
    stopping = ServerPolicy(template, "m", CARD, stop=("\nSearch:", "\nDocument "))
    plain = ServerPolicy(template, "m", CARD)

    stopping("c")
    plain("c")
    first, second = server.completions()

    assert first["stop"] == ["\nSearch:", "\nDocument "] and "stop" not in second
    assert stopping.params["stop"] == ["\nSearch:", "\nDocument "] and "stop" not in plain.params


def test_the_recorded_settings_are_integers_and_name_the_template() -> None:
    policy = ServerPolicy(ChatTemplate.of(FakeServer(), Thinking.ON), "m", CARD, seed=7, max_output=64)

    assert policy.params == {
        "presence_penalty_milli": 1500,
        "temperature_milli": 700,
        "top_k_milli": 20000,
        "top_p_milli": 800,
        "seed": 7,
        "n_predict": 64,
        "template": "chat",
        "thinking": "on",
        "opened": "<think>\n",
    }


class _Uncounted(FakeServer):
    """Answers completions without the counts of tokens."""

    def post(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        answer = super().post(path, body)

        return answer if path == "/apply-template" else {"content": answer["content"]}


def test_an_answer_without_counts_is_an_error_of_the_server() -> None:
    with pytest.raises(ServerError, match="counts"):
        ServerPolicy(ChatTemplate.of(_Uncounted(["x"]), Thinking.OFF), "m", CARD)("c")

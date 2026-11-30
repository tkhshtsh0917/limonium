"""A task carried to its end by a model behind a server: what the log records of each call."""

from __future__ import annotations

from typing import cast

from end_to_end_cases import CASES
from llama_setup import FakeServer
from world import open_task

from limonium.contract import OpType
from limonium.episode import carry_out
from limonium.llama import ChatTemplate, ServerPolicy, Thinking


def test_a_task_runs_to_its_answer_and_the_log_holds_the_opened_outputs_and_the_reported_counts() -> None:
    case = CASES[0]
    # The model thinks first; what it thinks is set aside by the parser.
    outputs = [f"I should look.</think>\n{output}" for output in case.outputs]
    server = FakeServer(outputs, evaluated=300, computed=40)
    policy = ServerPolicy(ChatTemplate.of(server, Thinking.ON), "model@1", {"temperature": 0.0})
    episode, ports = open_task(case.question, max_steps=len(outputs))

    carry_out(episode, policy)

    calls = [entry.op.body for entry in episode.kernel.entries() if entry.op.type is OpType.MODEL_CALLED]
    answer = episode.kernel.state.answer

    assert answer is not None and ports.blobs.get(answer.answer_blob) == b"Hana Mori"
    assert [ports.blobs.get(cast(str, call["output_blob"])).decode() for call in calls] == [
        f"<think>\n{output}" for output in outputs
    ]
    assert all((call["tokens_in"], call["tokens_cached"]) == (300, 260) for call in calls)
    assert [body["prompt"].startswith("<|im_start|>user\n") for body in server.completions()] == [True, True]

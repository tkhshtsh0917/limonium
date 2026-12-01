"""Whoever drives an episode records the calls it makes beside the policy, as calls of helpers for its own purposes."""

from __future__ import annotations

import json
from typing import cast

import pytest
from advice_setup import Sufficiency, advised
from world import open_task

from limonium import Completion
from limonium.accounting import usage
from limonium.calls import HELPER, RESERVED, HelperCall, helper_calls
from limonium.contract import OpType, OpValidationError, state_document
from limonium.episode import Advisers, EpisodeError
from limonium.ports import Advice

QUESTION = "Who founded Acme Robotics?"
SCORED = Advice("Which query is best?", Completion("the second", "scorer-model@1", tokens_in=20, tokens_out=3))
ANSWER = Completion(text="<answer>Hana Mori</answer>", model="script@1")


def test_a_call_is_recorded_as_one_call_of_a_helper_and_changes_no_state() -> None:
    episode, ports = open_task(QUESTION)
    before = dict(cast("dict[str, object]", state_document(episode.kernel.state)))

    episode.record_helper("score.queries", SCORED, "scorer@1")
    recorded = episode.kernel.entries()[-1].op

    # The state counts the ops of its log, and nothing else of it moves.
    assert state_document(episode.kernel.state) == {**before, "seq": cast(int, before["seq"]) + 1}
    assert (recorded.type, recorded.body["role"], recorded.body["purpose"]) == (
        OpType.MODEL_CALLED,
        HELPER,
        "score.queries",
    )
    assert json.loads(ports.blobs.get(cast(str, recorded.body["params_hash"]))) == {"helper": "scorer@1"}


def test_a_call_is_recorded_in_the_step_it_is_made_in_and_billed_with_the_helpers() -> None:
    episode, ports = open_task(QUESTION)

    episode.record_helper("score.queries", SCORED, "scorer@1")
    episode.context()
    episode.record_helper("score.queries", SCORED, "scorer@1")
    episode.step(Completion(text="Thinking.", model="script@1"))
    episode.record_helper("check.answer", SCORED, "checker@2")
    calls = helper_calls(episode.kernel.entries(), ports.blobs)

    assert [(call.step, call.purpose, call.name) for call in calls] == [
        (0, "score.queries", "scorer@1"),
        (1, "score.queries", "scorer@1"),
        (1, "check.answer", "checker@2"),
    ]
    assert calls[0] == HelperCall(
        0, "score.queries", "scorer@1", "scorer-model@1", "Which query is best?", "the second"
    )
    assert len(usage(episode.kernel.entries(), ports.blobs).helpers) == 3


def test_the_context_of_a_step_stays_the_same_when_a_call_is_recorded_while_it_is_shown() -> None:
    episode, _ = open_task(QUESTION)
    shown = episode.context()

    episode.record_helper("score.queries", SCORED, "scorer@1")

    assert episode.context() == shown


def test_no_call_is_recorded_once_the_episode_has_ended() -> None:
    episode, _ = open_task(QUESTION)

    episode.context()
    episode.step(ANSWER)

    with pytest.raises(EpisodeError):
        episode.record_helper("score.queries", SCORED, "scorer@1")


@pytest.mark.parametrize("purpose", sorted(RESERVED))
def test_the_purposes_of_the_harness_are_not_for_a_driver_to_use(purpose: str) -> None:
    episode, _ = open_task(QUESTION)
    entries = len(episode.kernel.entries())

    with pytest.raises(ValueError, match=purpose):
        episode.record_helper(purpose, SCORED, "scorer@1")

    assert len(episode.kernel.entries()) == entries


def test_a_purpose_must_be_written_as_the_contract_says() -> None:
    episode, _ = open_task(QUESTION)

    with pytest.raises(OpValidationError):
        episode.record_helper("Score Queries", SCORED, "scorer@1")


def test_the_calls_of_helpers_read_back_include_those_of_the_harness_with_their_names() -> None:
    episode, ports = advised(1, Advisers(stop=Sufficiency()))
    calls = helper_calls(episode.kernel.entries(), ports.blobs)

    assert calls
    assert {(call.purpose, call.name) for call in calls} == {("advice.stop", "sufficiency@1")}

"""Advisers are asked about every stop and every search, what they say is recorded, and nothing else changes."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import cast

from advice_setup import Sufficiency, Usefulness, advised

from limonium.calls import HELPER, advice_given, purpose_of
from limonium.contract import Entry, OpType, citable_claims
from limonium.episode import ADVISERS, HARNESS, Advisers
from limonium.gates import WindowDetection
from limonium.render import Ledger
from limonium.replay import replay
from limonium.symbols import Symbols


def _views(entries: Sequence[Entry]) -> list[object]:
    return [entry.op.body["view_hash"] for entry in entries if entry.op.type is OpType.VIEW_RENDERED]


def test_every_stop_and_every_search_is_advised_on_and_the_advice_is_recorded_in_order() -> None:
    stop, search = Sufficiency(), Usefulness()
    episode, ports = advised(1, Advisers(stop=stop, search=search))
    given = advice_given(episode.kernel.entries(), ports.blobs)
    claims = Symbols.of(episode.kernel.state).claims

    assert [(advice.step, advice.kind, advice.adviser) for advice in given] == [
        (1, "advice.search", "usefulness@1"),
        (2, "advice.stop", "sufficiency@1"),
        (3, "advice.search", "usefulness@1"),
        (4, "advice.stop", "sufficiency@1"),
    ]
    assert given[1].prompt == "Does 'Hana Mori' settle it?" and given[1].text == "sufficient 830"
    assert [cited for _, _, cited in stop.asked] == [[claims["c1"]], sorted([claims["c1"], claims["c2"]])]
    assert [query for query, _ in search.asked] == ["Acme Robotics founded", "Hana Mori born"]
    assert all(question is not None for _, question in search.asked)


def test_advice_is_recorded_as_calls_of_a_helper_whose_settings_name_the_adviser() -> None:
    episode, ports = advised(1, Advisers(stop=Sufficiency(), search=Usefulness()))
    calls = [entry.op.body for entry in episode.kernel.entries() if purpose_of(entry) is not None]
    settings = [json.loads(ports.blobs.get(cast(str, call["params_hash"]))) for call in calls]

    assert [call["role"] for call in calls] == [HELPER] * 4
    assert settings[:2] == [{"adviser": "usefulness@1"}, {"adviser": "sufficiency@1", "top_k_milli": 1000}]
    assert settings[2:] == settings[:2]


def test_advice_changes_neither_the_contexts_nor_what_the_task_establishes() -> None:
    plain, plain_ports = advised(1, Advisers())
    episode, ports = advised(1, Advisers(stop=Sufficiency(), search=Usefulness()))
    # The entries of the advice shift the positions of the others, and the settings name the advisers.
    state, before = episode.kernel.state, plain.kernel.state

    assert _views(episode.kernel.entries()) == _views(plain.kernel.entries())
    assert state.answer is not None and before.answer is not None
    assert (state.answer.answer_blob, state.answer.cited) == (before.answer.answer_blob, before.answer.cited)
    assert citable_claims(state) == citable_claims(before) and state.questions.keys() == before.questions.keys()
    assert advice_given(plain.kernel.entries(), plain_ports.blobs) == []


def test_the_advisers_are_named_in_the_settings_of_the_task_and_only_when_there_are_any() -> None:
    def limits(advisers: Advisers) -> dict[str, object]:
        episode, ports = advised(0, advisers)
        config = json.loads(ports.blobs.get(cast(str, episode.kernel.entries()[0].op.body["config_hash"])))

        return cast("dict[str, object]", config["settings"][HARNESS])

    assert limits(Advisers(stop=Sufficiency()))[ADVISERS] == {"advice.stop": "sufficiency@1"}
    assert ADVISERS not in limits(Advisers())


def test_an_answer_citing_what_is_not_known_is_advised_on_with_the_claims_that_are() -> None:
    stop = Sufficiency()
    outputs = ['<search question="q1">Acme Robotics founded</search>', '<answer cites="c9">Hana Mori</answer>']

    advised(0, Advisers(stop=stop), outputs)

    assert stop.asked[0][1:] == ("Hana Mori", [])


def test_a_replay_gives_the_recorded_advice_again_and_writes_the_same_log() -> None:
    episode, ports = advised(1, Advisers(stop=Sufficiency(), search=Usefulness()))
    entries = episode.kernel.entries()
    again = replay(entries, ports.blobs, Ledger(), WindowDetection()).kernel.entries()

    assert [entry.op for entry in again] == [entry.op for entry in entries]

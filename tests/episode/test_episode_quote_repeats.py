"""A quote not found again for the same claim: still looked for, and told so when the harness asks for it."""

from __future__ import annotations

import json
from typing import cast

from world import KeywordSearch, Library, scripted

from limonium import Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, OpType
from limonium.episode import HARNESS, QUOTE_REPEATS, Harness, QuoteRepeats
from limonium.gates import WindowDetection
from limonium.render import Ledger
from limonium.replay import replay

NOTE = '<note question="q1" as="n">She was born in Nagoya.<support>Hana Mori was born in Nagoya</support></note>'
# The quote is put forward twice before its document is fetched, and once after.
OUTPUTS = [NOTE, NOTE, '<search question="q1">Hana Mori born</search>', NOTE]


def _episode(quote_repeats: QuoteRepeats) -> tuple[Episode, Ports, list[str]]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(
        KeywordSearch(), Ledger(), Library(), 8, exhaustion=WindowDetection(), quote_repeats=quote_repeats
    )
    episode = Episode.open(TaskSpec("task-1", "Where was Hana Mori born?", Criteria(0, 1)), ports, harness)
    policy, contexts = scripted(OUTPUTS), []

    for _ in OUTPUTS:
        contexts.append(episode.context())
        episode.step(policy(contexts[-1]))

    return episode, ports, contexts


def _outcomes(episode: Episode) -> list[str]:
    return [
        str(entry.op.body["reason_code"]) if entry.op.type is OpType.PROPOSAL_REJECTED else "anchored"
        for entry in episode.kernel.entries()
        if entry.op.type in (OpType.PROPOSAL_REJECTED, OpType.LINK_ANCHORED)
    ]


def _settings(episode: Episode, ports: Ports) -> dict[str, object]:
    config = json.loads(ports.blobs.get(cast(str, episode.kernel.entries()[0].op.body["config_hash"])))
    return cast("dict[str, object]", config["settings"][HARNESS])


def test_by_default_a_quote_not_found_again_is_rejected_for_the_same_reason() -> None:
    episode, ports, _ = _episode(QuoteRepeats.SAME_REASON)

    assert _outcomes(episode) == ["quote_not_found", "quote_not_found", "anchored"]
    assert QUOTE_REPEATS not in _settings(episode, ports)


def test_a_harness_can_tell_the_model_it_repeats_a_quote_and_a_quote_found_later_is_still_anchored() -> None:
    episode, ports, contexts = _episode(QuoteRepeats.TOLD_AGAIN)

    assert _outcomes(episode) == ["quote_not_found", "quote_not_found_again", "anchored"]
    assert _settings(episode, ports)[QUOTE_REPEATS] == "told_again"
    assert "(quote, quote_not_found_again)" in contexts[2] and "copy the words of a document" in contexts[2]


def test_a_task_that_told_the_model_of_its_repeats_replays_to_the_same_log() -> None:
    episode, ports, _ = _episode(QuoteRepeats.TOLD_AGAIN)
    entries = episode.kernel.entries()
    again = replay(entries, ports.blobs, Ledger(), WindowDetection()).kernel.entries()

    assert [entry.op for entry in again] == [entry.op for entry in entries]

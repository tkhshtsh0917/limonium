"""Replay: what a task was opened with and what its tools reported comes back as it was."""

from __future__ import annotations

from collections.abc import Sequence

from end_to_end_cases import CASES
from replay_setup import FOUNDER, QUESTION, SEARCH, ops
from world import ACME, open_task

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, QuoteLimits
from limonium.episode import carry_out
from limonium.gates import WindowDetection
from limonium.render import Ledger
from limonium.replay import replay


def test_what_a_task_was_opened_with_and_what_its_tools_reported_is_replayed_as_it_was() -> None:
    class Flaky:
        """A search tool whose second document could not be fetched."""

        name = "flaky@1"

        def search(self, query: str) -> Sequence[Fetched]:
            page = "Acme Robotics was founded by Hana Mori in 1999."

            return [
                Fetched(self.name, ACME, "acme.example", page.encode()),
                Fetched(self.name, "https://gone.example/", "gone.example", b"Not found.", http_status=404),
            ]

    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock(1_764_403_200_000))
    spec = TaskSpec(
        "task-1", QUESTION, Criteria(1, 2), seed=7, quote_limits=QuoteLimits(15, 200), settings={"run": "replayed"}
    )
    episode = Episode.open(spec, ports, Harness(search=Flaky(), renderer=Ledger(), exhaustion=WindowDetection()))

    episode.context()
    episode.step(Completion(text=f"{SEARCH}{FOUNDER}", model="script@1", tokens_in=120, tokens_out=30, wall_ms=900))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())


def test_a_replay_gives_the_policy_the_settings_it_recorded() -> None:
    case = CASES[0]
    episode, ports = open_task(case.question, max_steps=len(case.outputs))
    outputs = iter(case.outputs)

    carry_out(episode, lambda context: Completion(next(outputs), "model@1", params={"temperature_milli": 700}))

    entries = episode.kernel.entries()
    again = replay(entries, ports.blobs, Ledger(), WindowDetection()).kernel.entries()

    assert [entry.op for entry in again] == [entry.op for entry in entries]

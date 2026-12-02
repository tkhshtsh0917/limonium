"""A search the task issued but got nothing back from before its process stopped is not a repeated search."""

from __future__ import annotations

from collections.abc import Sequence

from resume_setup import Dying, Stopped
from world import KeywordSearch, Library

from limonium import Completion, Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, Entry, OpType
from limonium.episode import Harness, Repeats
from limonium.gates import WindowDetection
from limonium.render import Ledger
from limonium.replay import replay

SEARCH = '<search question="q1">Acme Robotics founded</search>'


def _harness() -> Harness:
    return Harness(KeywordSearch(), Ledger(), Library(), 6, exhaustion=WindowDetection(), repeats=Repeats.TURNED_DOWN)


def _searched(last: int, times: int = 1) -> tuple[Sequence[Entry], Ports]:
    """Search ``times`` times, in as many steps, with a process that stops before writing past entry ``last``."""
    ports = Ports(log=Dying(last), blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec("task:acme", "Who founded Acme Robotics?", Criteria(0, 1))
    episode = Episode.open(spec, ports, _harness())

    try:
        for _ in range(times):
            episode.context()
            episode.step(Completion(text=SEARCH, model="script@1"))
    except Stopped:
        pass

    return ports.log.entries(), ports


def _again(entries: Sequence[Entry], ports: Ports) -> Episode:
    """Go on with the task and issue the same search once more."""
    episode = Episode.resume(Ports(log=MemoryLog(entries), blobs=ports.blobs, clock=ManualClock()), _harness())
    episode.context()
    episode.step(Completion(text=SEARCH, model="script@1"))

    return episode


def test_a_search_that_returned_nothing_before_its_process_stopped_is_carried_out_again() -> None:
    whole, _ = _searched(10**6)
    returned = next(entry.seq for entry in whole if entry.op.type is OpType.QUERY_RETURNED)

    for last in range(next(entry.seq for entry in whole if entry.op.type is OpType.QUERY_ISSUED), returned):
        entries, ports = _searched(last)
        episode = _again(entries, ports)
        types = [entry.op.type for entry in episode.kernel.entries()[len(entries) :]]

        assert OpType.QUERY_RETURNED in types and OpType.PROPOSAL_REJECTED not in types, last
        assert [
            entry.op
            for entry in replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection()).kernel.entries()
        ] == [entry.op for entry in episode.kernel.entries()]


def test_a_search_that_returned_is_still_turned_down_after_going_on() -> None:
    whole, _ = _searched(10**6, times=2)
    second = [entry.seq for entry in whole if entry.op.type is OpType.VIEW_RENDERED][1]
    entries, ports = _searched(second)
    episode = _again(entries, ports)
    rejected = [entry.op.body for entry in episode.kernel.entries() if entry.op.type is OpType.PROPOSAL_REJECTED]

    assert [body["reason_code"] for body in rejected] == ["already_searched"]


def test_a_search_made_again_after_going_on_is_turned_down_the_next_time() -> None:
    whole, _ = _searched(10**6)
    entries, ports = _searched(next(entry.seq for entry in whole if entry.op.type is OpType.QUERY_ISSUED))
    episode = _again(entries, ports)
    episode.context()
    episode.step(Completion(text=SEARCH, model="script@1"))
    last = episode.kernel.entries()[-1].op

    assert (last.type, last.body["reason_code"]) == (OpType.PROPOSAL_REJECTED, "already_searched")

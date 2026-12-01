"""A fetched source whose recording stopped part way is finished: what is missing is recorded, nothing twice."""

from __future__ import annotations

from collections.abc import Sequence

from limonium import Fetched, Kernel, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, Entry, OpType
from limonium.kernel.sources import unfinished_source

URL = "https://acme.example/about"


class Stopped(Exception):
    pass


class Dying(MemoryLog):
    def __init__(self, last: int) -> None:
        super().__init__()
        self._last = last

    def append(self, entry: Entry) -> None:
        if entry.seq > self._last:
            raise Stopped
        super().append(entry)


def _fetches(kernel: Kernel) -> None:
    """Fetch the page twice in vain and once more with new content, which replaces both earlier contents."""
    for content, status in ((b"first", 200), (b"second", 500), (b"third", 200)):
        kernel.record_source(Fetched("library@1", URL, "acme.example", content, http_status=status))


def _stopped(last: int) -> tuple[Sequence[Entry], Ports]:
    ports = Ports(log=Dying(last), blobs=MemoryBlobStore(), clock=ManualClock())

    try:
        _fetches(Kernel.open(TaskSpec("task:t", "Who?", Criteria(0, 1)), ports))
    except Stopped:
        pass

    return ports.log.entries(), ports


def _types(entries: Sequence[Entry]) -> list[OpType]:
    return [entry.op.type for entry in entries]


def test_a_fetch_stopped_after_any_of_its_entries_is_finished_as_it_would_have_been() -> None:
    whole, _ = _stopped(10**6)
    third = max(entry.seq for entry in whole if entry.op.type is OpType.SOURCE_FETCHED)

    assert _types(whole[third - 1 :]) == [
        OpType.SOURCE_FETCHED,
        OpType.SOURCE_INVALIDATED,
        OpType.SOURCE_INVALIDATED,
        OpType.TEXT_EXTRACTED,
    ]

    for last in range(third, len(whole)):
        entries, ports = _stopped(last)
        unfinished = unfinished_source(entries)
        assert unfinished is not None
        kernel = Kernel.resume(Ports(log=MemoryLog(entries), blobs=ports.blobs, clock=ManualClock()))
        kernel.finish_source(*unfinished)

        assert [entry.op for entry in kernel.entries()] == [entry.op for entry in whole]


def test_a_log_whose_last_fetch_was_finished_or_that_fetched_nothing_has_none_unfinished() -> None:
    whole, _ = _stopped(10**6)

    assert unfinished_source(whole) is None
    assert unfinished_source(whole[:1]) is None

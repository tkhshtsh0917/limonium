"""The adapters that ship with the package: memory stores, clocks and the plain-text extractor."""

from __future__ import annotations

import pytest

from limonium import BlobNotFound, ManualClock, MemoryBlobStore, MemoryLog, PlainText, SystemClock
from limonium.contract import Entry, Op, OpType, blob_id


def entry(seq: int) -> Entry:
    op = Op(type=OpType.STOP_REQUESTED, task="task-1", step=0, actor="policy:model@1", body={})

    return Entry(seq=seq, at=0, op=op)


def test_a_blob_is_stored_under_the_digest_of_its_content() -> None:
    blobs = MemoryBlobStore()

    blob = blobs.put(b"page")

    assert blob == blob_id(b"page")
    assert blobs.get(blob) == b"page"
    assert blob in blobs


def test_storing_the_same_content_again_changes_nothing() -> None:
    blobs = MemoryBlobStore()

    assert blobs.put(b"page") == blobs.put(b"page")


def test_a_blob_that_was_never_stored_is_not_found() -> None:
    blobs = MemoryBlobStore()

    with pytest.raises(BlobNotFound):
        blobs.get(blob_id(b"page"))

    assert blob_id(b"page") not in blobs


def test_a_log_returns_its_entries_in_the_order_they_were_appended() -> None:
    log = MemoryLog()

    log.append(entry(1))
    log.append(entry(2))

    assert [item.seq for item in log.entries()] == [1, 2]


def test_a_fork_of_a_log_shares_the_entries_so_far_and_grows_on_its_own() -> None:
    log = MemoryLog([entry(1)])
    fork = log.fork()

    fork.append(entry(2))
    log.append(entry(3))

    assert [item.seq for item in log.entries()] == [1, 3]
    assert [item.seq for item in fork.entries()] == [1, 2]
    assert fork.entries()[0] is log.entries()[0]


def test_a_manual_clock_moves_only_when_it_is_advanced() -> None:
    clock = ManualClock(1_000)

    before = clock.now_ms()
    clock.advance(250)

    assert (before, clock.now_ms()) == (1_000, 1_250)


def test_a_manual_clock_may_stand_still() -> None:
    clock = ManualClock(1_000)

    clock.advance(0)

    assert clock.now_ms() == 1_000


def test_a_manual_clock_does_not_go_back() -> None:
    with pytest.raises(ValueError):
        ManualClock().advance(-1)


def test_the_system_clock_tells_the_time_in_milliseconds() -> None:
    year_2020, year_2100 = 1_577_836_800_000, 4_102_444_800_000

    assert year_2020 < SystemClock().now_ms() < year_2100


def test_plain_text_keeps_utf8_and_replaces_what_is_not() -> None:
    extractor = PlainText()

    assert extractor.extract("設立 1999".encode()) == "設立 1999".encode()
    assert extractor.extract(b"caf\xe9").decode("utf-8") == "caf�"
    assert extractor.name == "plain@1"

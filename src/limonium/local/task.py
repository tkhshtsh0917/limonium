"""A task kept on disk while it runs: the segments synced so far, and the open log of the entries since."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from types import TracebackType

from ..clocks import SystemClock
from ..contract import Entry
from ..kernel import Ports
from ..memory import MemoryLog
from ..ports import Clock
from .blobs import DirectoryBlobStore
from .errors import StoredTaskError
from .holding import held_epoch, hold_epoch, own_open_log
from .layout import latest_manifest, task_directory
from .loading import load_task
from .objects import DirectoryObjectStore
from .openlog import OPEN, adopt_segment
from .running import FileLog
from .steps import emptied, expect_discardable, synced
from .tail import held_by_one_writer


class RunningTask:
    """The task kept under ``name`` below ``root``, opened by one writer to run it: its log and its blobs.

    The log joins the entries synced so far with the open log, `open.jsonl`, which holds every entry
    since and is on disk as each is recorded. `sync` turns the open log into the next segment and
    writes the next generation. Opening finishes a sync that stopped after the open log was renamed,
    unless another writer wrote a generation since. A task whose opening stopped before its first
    step is opened again after `discard_opening`.

    The task holds off other running tasks, not writers through a store. A writer that takes the task
    over (`take_over`) makes its next sync fail. The open log is kept, also when the sync had stopped
    after its rename, but its entries were recorded at an earlier epoch: opening the task again stops
    with `TaskTakenOver` until the open log is moved aside. If that writer wrote more entries since,
    an open log does not follow its log, and opening stops with `StoredTaskError` instead; a sync
    that had stopped after its rename has no open log left, and its segment stays unread while the
    task opens after that writer's generation. Take a task over only when its running task is gone.

    Raises:
        StoredTaskError: if another writer holds the task, or its files do not agree.
        TaskTakenOver: if the open log holds entries recorded before the task was taken over.
    """

    def __init__(self, root: Path | str, name: str) -> None:
        self._root, self._name = Path(root), name
        self._directory = task_directory(self._root, name)
        self._lock = held_by_one_writer(self._directory)
        self.blobs = DirectoryBlobStore(self._root)

        try:
            before = held_epoch(self._lock)
            adopt_segment(self._root, name)
            manifest = latest_manifest(DirectoryObjectStore(self._root), name)
            epoch = 0 if manifest is None or manifest.epoch is None else manifest.epoch
            self._generation = 0 if manifest is None else manifest.generation
            self._synced = load_task(self._root, name).entries if self._generation else ()
            self._open = own_open_log(self._directory, len(self._synced) + 1, before, epoch, name)
            hold_epoch(self._lock, epoch)
            self._failed = False
        except BaseException:
            self._lock.close()
            raise

    def append(self, entry: Entry) -> None:
        """Add ``entry`` at the end of the open log, and return once it is on disk.

        Raises:
            StoredTaskError: if a sync of this task failed: close it and open it again.
        """
        self._expect_usable()
        self._open.append(entry)

    def entries(self) -> Sequence[Entry]:
        """Return every entry of the task so far, synced or not, in order."""
        return (*self._synced, *self._open.entries())

    def fork(self) -> MemoryLog:
        """Return a log in memory with the entries so far, which grows on its own."""
        return MemoryLog(self.entries())

    def ports(self, clock: Clock | None = None) -> Ports:
        """Return ports that keep the task's log and blobs here, for `Episode.open` or `Episode.resume`."""
        return Ports(log=self, blobs=self.blobs, clock=clock or SystemClock())

    def sync(self) -> int:
        """Turn the open log into the next segment and write the next generation. Return the latest generation.

        When nothing was recorded since the last sync, nothing is written.

        Raises:
            StoredTaskError: if another writer wrote a generation since, or a sync of this task failed.
                After a failed sync the task takes nothing more: close it and open it again.
        """
        self._expect_usable()
        opened, entries = self._open.entries(), self.entries()

        if opened:
            try:
                self._generation = synced(self._root, self._name, self._generation, entries, opened[0].seq, self.blobs)
                self._reopened(tuple(entries))
            except BaseException:
                # The open log may be a segment now: nothing more is written through this task.
                self._failed = True
                self._open.close()
                raise

        return self._generation

    def discard_opening(self) -> None:
        """Remove what an opening that stopped before the first step recorded, so the task can be opened again.

        Raises:
            StoredTaskError: if the task began its first step, entries of it were synced, or a sync
                of this task failed.
        """
        self._expect_usable()
        expect_discardable(self._directory, len(self._synced), self._open.entries())
        self._open.close()
        emptied(self._directory)
        self._reopened(self._synced)

    def _expect_usable(self) -> None:
        if self._failed:
            raise StoredTaskError(f"a sync of {self._name!r} failed: close the task and open it again")

    def _reopened(self, synced: Sequence[Entry]) -> None:
        """Open the open log again, after the entries ``synced`` that the segments hold."""
        self._open.close()
        reopened = FileLog(self._directory / OPEN, first=len(synced) + 1)
        self._synced, self._open = tuple(synced), reopened

    def close(self) -> None:
        """Let go of the open log and of the task, so that another writer may open it."""
        self._open.close()
        self._lock.close()

    def __enter__(self) -> RunningTask:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self.close()

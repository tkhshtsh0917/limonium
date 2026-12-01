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
from .generations import commit, next_manifest
from .layout import latest_manifest, task_directory
from .lines import referenced_blobs
from .loading import load_task
from .openlog import OPEN, adopt_segment, renamed_to_segment
from .running import FileLog
from .tail import open_locked


class RunningTask:
    """The task kept under ``name`` below ``root``, opened by one writer to run it: its log and its blobs.

    The log joins the entries synced so far with the open log, `open.jsonl`, which holds every entry
    since and is on disk as each is recorded. `sync` turns the open log into the next segment and
    writes the next generation. Opening finishes a sync that stopped after the open log was renamed.

    Raises:
        StoredTaskError: if another writer holds the task, or its files do not agree.
    """

    def __init__(self, root: Path | str, name: str) -> None:
        self._root = Path(root)
        self._directory = task_directory(self._root, name)
        self._directory.mkdir(parents=True, exist_ok=True)
        self._lock = open_locked(self._directory / "writer.lock")
        self.blobs = DirectoryBlobStore(self._root)

        try:
            adopt_segment(self._root, self._directory)
            manifest = latest_manifest(self._directory)
            self._synced = load_task(self._root, name).entries if manifest is not None else ()
            self._open = FileLog(self._directory / OPEN, first=len(self._synced) + 1)
        except BaseException:
            self._lock.close()
            raise

    def append(self, entry: Entry) -> None:
        """Add ``entry`` at the end of the open log, and return once it is on disk."""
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
        """
        opened, entries = self._open.entries(), self.entries()
        manifest = latest_manifest(self._directory)

        if not opened:
            return 0 if manifest is None else manifest.generation

        segment = renamed_to_segment(self._directory, entries, opened[0].seq)
        generation = commit(
            self._directory, next_manifest(manifest, entries, segment, referenced_blobs(entries, self.blobs))
        )

        self._open.close()
        self._synced = tuple(entries)
        self._open = FileLog(self._directory / OPEN, first=len(entries) + 1)

        return generation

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

"""Carrying a recorded task out again through a fresh episode, and comparing where it arrives."""

from __future__ import annotations

from collections.abc import Sequence

from ..clocks import ManualClock
from ..contract import Entry, OpType, fold, state_hash
from ..episode import Episode, EpisodeError
from ..extract import PlainText
from ..kernel import Ports
from ..ports import BlobStore, Exhaustion, Extractor, Renderer
from .capped import CappedLog, Halted
from .recorded import recorded_harness, recorded_spec
from .runs import Runs
from .tools import ReplayError


def replay(
    entries: Sequence[Entry],
    blobs: BlobStore,
    renderer: Renderer,
    exhaustion: Exhaustion,
    extractor: Extractor | None = None,
) -> Episode:
    """Carry the task of the log ``entries`` out again from what was recorded, and return the episode.

    The log must be one that an episode wrote. The renderer, the detector and the extractor must be
    those the task was opened with. Where the task went on after its process stopped, the replay
    stops where it stopped, and goes on the same way.

    Raises:
        ReplayError: if the replay renders another context than the log did, or arrives at another state.
        BlobNotFound: if an output or a document that the log names is not in ``blobs``.
    """
    log = CappedLog()
    ports = Ports(log=log, blobs=blobs, clock=ManualClock(), extractor=extractor or PlainText())
    runs = Runs(entries)
    log.limit = runs.limit(0)
    harness = recorded_harness(entries, blobs, renderer, exhaustion, runs.part(0))
    episode = Episode.open(recorded_spec(entries, blobs), ports, harness)

    for number in range(len(runs)):
        if number:
            log.limit = runs.limit(number)
            harness = recorded_harness(entries, blobs, renderer, exhaustion, runs.part(number))
            episode = Episode.resume(ports, harness)

        _carry_out_run(episode, log, runs, number, blobs)

    _compare(entries, episode)

    return episode


def _carry_out_run(episode: Episode, log: CappedLog, runs: Runs, number: int, blobs: BlobStore) -> None:
    """Do again what was done in run ``number``, until it ends or reaches where its process stopped.

    A run stops where its process stopped: at the limit of the log, or there asking a tool or a helper
    for what the log does not hold, since the process never recorded it.
    """
    for entry in runs.driven(number):
        try:
            runs.carry_out(episode, entry, blobs)
        except Halted:
            return
        except ReplayError:
            if len(log.entries()) != log.limit:
                raise
            return
        except EpisodeError as error:
            raise ReplayError("the replay ended before the log did") from error


def _compare(entries: Sequence[Entry], episode: Episode) -> None:
    views = [entry.op for entry in entries if entry.op.type is OpType.VIEW_RENDERED]
    again = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.VIEW_RENDERED]

    # A replay that renders more or fewer contexts arrives at another position, so at another state.
    for recorded, rendered in zip(views, again, strict=False):
        if recorded.body["view_hash"] != rendered.body["view_hash"]:
            raise ReplayError(f"the context of step {recorded.step} differs from the one in the log")

    if state_hash(episode.kernel.state) != state_hash(fold(entries)):
        raise ReplayError("the replay arrives at another state than the log")

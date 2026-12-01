"""Carrying a recorded task out again through a fresh episode, and comparing where it arrives."""

from __future__ import annotations

from collections.abc import Sequence

from ..calls import is_policy_call
from ..clocks import ManualClock
from ..contract import Entry, OpType, fold, state_hash
from ..episode import Episode, EpisodeError
from ..extract import PlainText
from ..kernel import Ports
from ..memory import MemoryLog
from ..ports import BlobStore, Exhaustion, Extractor, Renderer
from .completions import recorded_completion
from .outside import OutsideCalls
from .recorded import recorded_harness, recorded_spec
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
    those the task was opened with.

    Raises:
        ReplayError: if the replay renders another context than the log did, or arrives at another state.
        BlobNotFound: if an output or a document that the log names is not in ``blobs``.
    """
    ports = Ports(log=MemoryLog(), blobs=blobs, clock=ManualClock(), extractor=extractor or PlainText())
    episode = Episode.open(recorded_spec(entries, blobs), ports, recorded_harness(entries, blobs, renderer, exhaustion))
    calls = [entry.op for entry in entries if is_policy_call(entry)]
    views = [entry.op for entry in entries if entry.op.type is OpType.VIEW_RENDERED]

    outside = OutsideCalls(entries, blobs)

    try:
        for shown, call in enumerate(calls):
            outside.record_before(episode, shown)
            episode.context()
            outside.record_shown(episode, shown + 1)
            episode.step(recorded_completion(call.body, blobs))

        outside.record_before(episode, len(calls))

        if len(views) > len(calls):
            episode.context()
            outside.record_shown(episode, len(views))
    except EpisodeError as error:
        raise ReplayError("the replay ended before the log did") from error

    again = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.VIEW_RENDERED]

    for recorded, rendered in zip(views, again, strict=True):
        if recorded.body["view_hash"] != rendered.body["view_hash"]:
            raise ReplayError(f"the context of step {recorded.step} differs from the one in the log")

    if state_hash(episode.kernel.state) != state_hash(fold(entries)):
        raise ReplayError("the replay arrives at another state than the log")

    return episode

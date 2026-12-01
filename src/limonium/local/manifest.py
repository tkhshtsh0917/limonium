"""The manifest of a task on disk: which segments and blobs make up the task in one generation."""

from __future__ import annotations

from dataclasses import dataclass

from ..contract import CONTRACT_VERSION, CanonicalValue, canonical_bytes

# The format of a task on disk. It changes when a reader of the former format would read a task wrongly.
FORMAT = "limonium-task@2"
# The format before it, which named the digest of the bytes of a log, not its head. It is read, and never written anew.
FORMER_FORMAT = "limonium-task@1"


@dataclass(frozen=True, slots=True)
class Segment:
    """Entries `first` to `last` (their `seq`) of a log, in the file `key` under the task's directory.

    `head` is the head of the log after the entry `last`. A manifest of the former format names none.
    """

    first: int
    last: int
    key: str
    size: int
    sha256: str
    head: str | None = None


@dataclass(frozen=True, slots=True)
class Manifest:
    """A task as one generation of its manifest describes it.

    `log_head` is the head of the log, and `blobs` are the blobs the entries refer to. A manifest of the
    former format names no head: it names `log_sha256`, the digest of the segments joined in order.
    """

    task: str
    generation: int
    segments: tuple[Segment, ...]
    entries: int
    log_head: str | None
    state_hash: str
    sealed: bool
    blobs: tuple[str, ...]
    log_sha256: str | None = None

    @property
    def format(self) -> str:
        """The format this manifest is written in."""
        return FORMAT if self.log_head is not None else FORMER_FORMAT

    def to_bytes(self) -> bytes:
        """Return the manifest in canonical JSON, in the format it is in."""
        document: dict[str, CanonicalValue] = {
            "format": self.format,
            "contract": CONTRACT_VERSION,
            "task": self.task,
            "generation": self.generation,
            "segments": [_segment_document(segment) for segment in self.segments],
            "entries": self.entries,
            "state_hash": self.state_hash,
            "sealed": self.sealed,
            "blobs": list(self.blobs),
        }
        named = ("log_head", self.log_head) if self.log_head is not None else ("log_sha256", self.log_sha256)

        return canonical_bytes({**document, named[0]: named[1]})


def _segment_document(segment: Segment) -> CanonicalValue:
    document: dict[str, CanonicalValue] = {
        "first": segment.first,
        "last": segment.last,
        "key": segment.key,
        "size": segment.size,
        "sha256": segment.sha256,
    }

    return document if segment.head is None else {**document, "head": segment.head}

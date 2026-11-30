"""The manifest of a task on disk: which segments and blobs make up the task in one generation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from ..contract import CONTRACT_VERSION, CanonicalValue, canonical_bytes
from .errors import StoredTaskError

# The format of a task on disk. It changes when a reader of the former format would read a task wrongly.
FORMAT = "limonium-task@1"


@dataclass(frozen=True, slots=True)
class Segment:
    """Entries `first` to `last` (their `seq`) of a log, in the file `key` under the task's directory."""

    first: int
    last: int
    key: str
    size: int
    sha256: str


@dataclass(frozen=True, slots=True)
class Manifest:
    """A task as one generation of its manifest describes it.

    `log_sha256` is the digest of the segments joined in order. `blobs` are the blobs the entries refer to.
    """

    task: str
    generation: int
    segments: tuple[Segment, ...]
    entries: int
    log_sha256: str
    state_hash: str
    sealed: bool
    blobs: tuple[str, ...]

    def to_bytes(self) -> bytes:
        """Return the manifest in canonical JSON."""
        segments: list[CanonicalValue] = [
            {"first": s.first, "last": s.last, "key": s.key, "size": s.size, "sha256": s.sha256} for s in self.segments
        ]
        document: dict[str, CanonicalValue] = {
            "format": FORMAT,
            "contract": CONTRACT_VERSION,
            "task": self.task,
            "generation": self.generation,
            "segments": segments,
            "entries": self.entries,
            "log_sha256": self.log_sha256,
            "state_hash": self.state_hash,
            "sealed": self.sealed,
            "blobs": list(self.blobs),
        }

        return canonical_bytes(document)

    @classmethod
    def from_bytes(cls, data: bytes, where: str) -> Manifest:
        """Read a manifest written in this format and under this version of the contract.

        Raises:
            StoredTaskError: if ``data`` is not such a manifest. ``where`` names it in the message.
        """
        try:
            document: Any = json.loads(data)
            _expect(document["format"] == FORMAT and document["contract"] == CONTRACT_VERSION, where)

            return cls(
                task=document["task"],
                generation=document["generation"],
                segments=tuple(Segment(**segment) for segment in document["segments"]),
                entries=document["entries"],
                log_sha256=document["log_sha256"],
                state_hash=document["state_hash"],
                sealed=document["sealed"],
                blobs=tuple(document["blobs"]),
            )
        except (ValueError, KeyError, TypeError) as error:
            raise StoredTaskError(f"{where} is not a manifest of {FORMAT}: {error}") from error


def _expect(holds: bool, where: str) -> None:
    if not holds:
        raise StoredTaskError(f"{where} is written in another format or under another version of the contract")

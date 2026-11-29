"""Identifiers: digests of what a thing is, so that the same thing gets the same identifier.

Every identity carries its kind, so a question and a hypothesis with the same text do not collide.
"""

from __future__ import annotations

from dataclasses import dataclass

from .canonical import CanonicalValue
from .hashing import digest_of, is_digest, sha256_hex
from .normalize import norm_v1


@dataclass(frozen=True, slots=True)
class Span:
    """A half-open byte range ``[start, end)`` of a text blob.

    The range is checked for shape only. Whether it lies inside the blob and on character boundaries
    can be decided only with the blob's bytes.

    Raises:
        ValueError: if ``text_blob`` is not a digest, or the range is empty or negative.
    """

    text_blob: str
    start: int
    end: int

    def __post_init__(self) -> None:
        if not is_digest(self.text_blob):
            raise ValueError(f"text_blob is not a digest: {self.text_blob!r}")

        if not 0 <= self.start < self.end:
            raise ValueError(f"the byte range [{self.start}, {self.end}) is empty or negative")


def blob_id(data: bytes) -> str:
    """Identify a blob by the digest of its bytes."""
    return sha256_hex(data)


def span_id(span: Span) -> str:
    """Identify a span by its blob and byte range."""
    return digest_of({"kind": "span", "text_blob": span.text_blob, "start": span.start, "end": span.end})


def question_id(task: str, text: str) -> str:
    """Identify a question within a task by its normalized text."""
    return digest_of({"kind": "question", "task": task, "text": norm_v1(text)})


def query_id(tool: str, text: str) -> str:
    """Identify a query by the tool and its normalized text, independently of the task."""
    return digest_of({"kind": "query", "tool": tool, "text": norm_v1(text)})


def keyed_claim_id(task: str, key: CanonicalValue) -> str:
    """Identify a claim within a task by its key, such as a candidate and a constraint.

    Raises:
        CanonicalEncodingError: if ``key`` has no canonical form.
    """
    return digest_of({"kind": "claim", "task": task, "key": key})


def text_claim_id(task: str, text: str) -> str:
    """Identify a claim without a key within a task by its normalized text."""
    return digest_of({"kind": "claim", "task": task, "text": norm_v1(text)})


def hypothesis_id(task: str, text: str) -> str:
    """Identify a hypothesis within a task by its normalized text."""
    return digest_of({"kind": "hypothesis", "task": task, "text": norm_v1(text)})

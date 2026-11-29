"""What a task was opened with, where its sources stand, and the answer it committed to."""

from __future__ import annotations

from dataclasses import dataclass

from ..canonical import CanonicalValue
from ..criteria import Criteria


@dataclass(frozen=True, slots=True)
class Opening:
    """What `TASK_OPENED` fixed for the whole task."""

    question_text: str
    config_hash: str
    seed: int
    criteria: Criteria
    versions: CanonicalValue
    parent: CanonicalValue | None = None


@dataclass(frozen=True, slots=True)
class Source:
    """A URL: the site it belongs to, and the content it was found to serve no longer."""

    site: str
    dead: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Answer:
    """The answer the task committed to, and the claims it cites."""

    answer_blob: str
    seq: int
    cited: tuple[str, ...] = ()

"""Gates: how far a task has come, when a search has run dry, and what holds an answer back.

Nothing here is recorded. Each function reads a state or a log, and gives the same answer whenever
it is asked again at the same point.
"""

from .objections import CITED_NOT_CITABLE, CONFLICT_BLOCKING, REQUIRED_OPEN, UNKNOWN_REFERENCE, objections
from .progress import progress, question_progress
from .rate import RateDetection
from .window import NoDetection, WindowDetection

__all__ = [
    "CITED_NOT_CITABLE",
    "CONFLICT_BLOCKING",
    "NoDetection",
    "REQUIRED_OPEN",
    "RateDetection",
    "UNKNOWN_REFERENCE",
    "WindowDetection",
    "objections",
    "progress",
    "question_progress",
]

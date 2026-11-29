"""Standing: what the facts of a state amount to under the task's criteria.

Nothing here is recorded. The standing of a claim or a question is computed from the state whenever
it is needed, so no actor can declare a claim supported.
"""

from .claims import citable_claims, claim_standings
from .live import LiveLink, live_contents, live_links, live_site, live_url
from .pools import equation_stands
from .questions import question_standings
from .standing import ClaimStanding, ClaimStatus, QuestionStanding, QuestionStatus

__all__ = [
    "ClaimStanding",
    "ClaimStatus",
    "LiveLink",
    "QuestionStanding",
    "QuestionStatus",
    "citable_claims",
    "claim_standings",
    "equation_stands",
    "live_contents",
    "live_links",
    "live_site",
    "live_url",
    "question_standings",
]

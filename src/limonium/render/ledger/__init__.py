"""The renderer `ledger@1`: the context shows where the task stands, not how it got there.

A context has three parts. The head never changes: the guide and the question. The settled part
holds the questions that are closed, with the claims they were closed by; it grows by appending, so
that a provider can read it from its cache, and it is rewritten only by the rule in `settled`. The
working part changes with every step: the open questions with their claims and quotes, the other
claims, ideas, the searches so far, and the last step as it happened.

Only the last step is shown as history: what the model wrote last, and what followed. What an
earlier step established is in the state; what it did not establish is gone from the context, though
never from the log.
"""

from .ledger import Ledger
from .setup import Selection

__all__ = ["Ledger", "Selection"]

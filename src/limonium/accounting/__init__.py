"""Accounting: what a task cost, computed from its log.

Costs are never stored. Every op that spends something records what it spent, so the bill can be
written out for any prefix of a log, and two ways of running a task can be compared at an equal
budget.

The cost of a model call follows what providers charge for. A context is compared with the context
of the call before it: the part they share from the start is read from the cache, the rest is new
input. A context that grows by appending is cheap; one that changes near its start is paid for in
full. `usage` counts the tokens with the task's own counter, so that bill does not depend on what a
provider reports.

Not every way of running a model reads from its cache all that two contexts share. `reported_usage`
is the bill with the tokens as the side that ran the model reported them. Where two ways of running
a task are compared, both bills are worth reporting.

Keeping tasks in a store of objects is counted apart, as it happens (`StoreCounts`,
`CountedObjectStore`): a log does not record how its task was kept.
"""

from .billing import usage
from .estimate import ByteEstimate
from .prices import DEFAULT_PRICES, CallCost, Prices, Usage
from .reported import reported_usage
from .storage import CountedObjectStore, StoreCounts

__all__ = [
    "ByteEstimate",
    "CallCost",
    "CountedObjectStore",
    "DEFAULT_PRICES",
    "Prices",
    "StoreCounts",
    "Usage",
    "reported_usage",
    "usage",
]

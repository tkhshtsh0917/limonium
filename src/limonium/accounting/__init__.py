"""Accounting: what a task cost, computed from its log.

Costs are never stored. Every op that spends something records what it spent, so the bill can be
written out for any prefix of a log, and two ways of running a task can be compared at an equal
budget.

The cost of a model call follows what providers charge for. A context is compared with the context
of the call before it: the part they share from the start is read from the cache, the rest is new
input. A context that grows by appending is cheap; one that changes near its start is paid for in
full. Tokens are counted with the task's own counter, so the bill does not depend on what a provider
reports.
"""

from .billing import usage
from .estimate import ByteEstimate
from .prices import DEFAULT_PRICES, CallCost, Prices, Usage

__all__ = ["ByteEstimate", "CallCost", "DEFAULT_PRICES", "Prices", "Usage", "usage"]

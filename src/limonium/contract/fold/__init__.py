"""Folding a log into a state, and the invariants every recorded op satisfies.

`check` decides whether an op may be recorded next and `advance` records an entry that passes. The
kernel runs the same check before it commits, so a log that folds is a log the kernel could have
written, and a log that does not fold names the invariant it breaks.

The checks here need the log alone. Whether a span lies inside its text on character boundaries can
be decided only with the text, and is checked where the text is at hand.
"""

from .folding import advance, begin, check, fold, has_fact
from .violations import LogInvariantError, Violation

__all__ = ["LogInvariantError", "Violation", "advance", "begin", "check", "fold", "has_fact"]

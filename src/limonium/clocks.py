"""Clocks: the real one, and one that moves only when told to."""

from __future__ import annotations

import time


class SystemClock:
    """The time of the machine."""

    def now_ms(self) -> int:
        """Return the current time as Unix milliseconds (UTC)."""
        return time.time_ns() // 1_000_000


class ManualClock:
    """A clock for tests and replays: it shows the same time until it is advanced."""

    def __init__(self, now_ms: int = 0) -> None:
        self._now_ms = now_ms

    def now_ms(self) -> int:
        """Return the time the clock was set or advanced to."""
        return self._now_ms

    def advance(self, milliseconds: int) -> None:
        """Move the clock forward.

        Raises:
            ValueError: if ``milliseconds`` is negative.
        """
        if milliseconds < 0:
            raise ValueError(f"a clock does not go back, got {milliseconds}")

        self._now_ms += milliseconds

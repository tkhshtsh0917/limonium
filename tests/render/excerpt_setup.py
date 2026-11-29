"""A counter that counts characters, and the room it leaves: shared by the tests of excerpts."""

from __future__ import annotations


class Characters:
    """Counts a token for every character."""

    name = "characters@test"

    def count(self, text: str) -> int:
        return len(text)


COUNTER = Characters()
REACH = 240
ROOM_FOR_ONE = 2 * REACH + 20
ROOM_FOR_TWO = 4 * REACH + 40

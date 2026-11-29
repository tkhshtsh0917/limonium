"""A question, the outputs that answer it and the ops of a log: shared by the tests of replay."""

from __future__ import annotations

from collections.abc import Sequence

from world import ACME

from limonium.contract import Entry, Op

QUESTION = "Who founded Acme Robotics?"
SEARCH = '<search question="q1">Acme Robotics founded</search>'
FOUNDER = '<note question="q1">Hana Mori founded it.<support>founded by Hana Mori in 1999</support></note>'
ANSWER = '<answer cites="c1">Hana Mori</answer>'
OUTPUTS = [
    f"I look it up.\n{SEARCH}",
    f'<open>{ACME}</open><open>https://nowhere.example/</open>{FOUNDER}<question parent="q1">When?</question>',
    '<answer cites="c9">Hana Mori</answer><search>nothing like this</search>',
    ANSWER,
]


def ops(entries: Sequence[Entry]) -> list[Op]:
    return [entry.op for entry in entries]

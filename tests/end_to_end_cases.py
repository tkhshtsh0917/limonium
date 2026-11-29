"""Questions over the fixed corpus, with what is known about them and what a scripted policy writes."""

from __future__ import annotations

from dataclasses import dataclass

from world import ACME, MORI


@dataclass(frozen=True)
class Case:
    """A question, what is known about it from outside, and what a scripted policy writes step by step."""

    question: str
    parts: tuple[str, ...]
    answer: str | None
    evidence: tuple[str, ...]
    outputs: tuple[str, ...]
    vetoes: int
    total: int


CASES = [
    Case(
        question="Who founded Acme Robotics?",
        parts=(),
        answer="Hana Mori",
        evidence=(ACME,),
        outputs=(
            '<search question="q1">Acme Robotics founded</search>',
            '<note question="q1" as="n">Hana Mori founded Acme Robotics.'
            '<support>founded by Hana Mori in 1999</support></note><answer cites="n">Hana Mori</answer>',
        ),
        vetoes=0,
        total=1_000 + 100 + 30 - 5,
    ),
    Case(
        question="Where was the founder of Acme Robotics born?",
        parts=("Who founded Acme Robotics?",),
        answer="Nagoya",
        evidence=(ACME, MORI),
        outputs=(
            '<search question="q2">Acme Robotics founded</search>',
            '<note question="q2" as="f">Hana Mori founded Acme Robotics.'
            '<support>founded by Hana Mori in 1999</support></note><answer cites="f">Hana Mori</answer>',
            '<close question="q2" claims="c1"/><search question="q1">Hana Mori born</search>',
            '<note question="q1" as="b">Hana Mori was born in Nagoya.<support>born in Nagoya in 1960</support></note>'
            '<answer cites="b c1">Nagoya</answer>',
        ),
        vetoes=1,
        total=1_000 + 200 + (30 + 40 + 30) - 10 - 200,
    ),
    Case(
        question="Who designed the first robot of Acme Robotics?",
        parts=(),
        answer=None,
        evidence=(),
        outputs=(
            '<search question="q1">first robot designed</search>',
            '<search question="q1">Acme Robotics founded</search><search question="q1">ACME  robotics founded</search>',
            "<hypothesis>The founder may have designed it.</hypothesis>",
        ),
        vetoes=0,
        total=-15 - 50,
    ),
]

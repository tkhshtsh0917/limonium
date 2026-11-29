"""A task opened on fresh stores, and ways to read its log: shared by the tests of the kernel."""

from __future__ import annotations

from limonium import Fetched, Kernel, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import ClaimStatus, Criteria, OpType, QuoteLimits, claim_standings, text_claim_id

TASK = "task-1"
POLICY = "policy:model@1"
START = 1_764_403_200_000
URL = "https://example.org/a"

PAGE = b"The company was founded by X in 1999. It moved to Osaka in 2005."
REWRITTEN = b"The company was founded by Y in 2001."
CLAIM = "The company was founded by X."
QUOTE = "founded by X in 1999"


def open_task(*, quote_limits: QuoteLimits | None = None) -> tuple[Kernel, Ports, ManualClock]:
    clock = ManualClock(START)
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=clock)
    spec = TaskSpec(
        task=TASK,
        question_text="Who founded the company?",
        criteria=Criteria(required_tier=0, min_sources=1),
        quote_limits=quote_limits or QuoteLimits(),
        settings={"note": "test"},
    )

    return Kernel.open(spec, ports), ports, clock


def fetched(url: str = URL, content: bytes = PAGE, *, http_status: int = 200, site: str = "example.org") -> Fetched:
    return Fetched(tool="fetch@1", url=url, site=site, content=content, http_status=http_status)


def note_claim(kernel: Kernel, text: str = CLAIM) -> str:
    claim = text_claim_id(TASK, text)

    kernel.record(OpType.CLAIM_NOTED, POLICY, {"claim_id": claim, "text": text})

    return claim


def types(kernel: Kernel) -> list[OpType]:
    return [entry.op.type for entry in kernel.entries()]


def status(kernel: Kernel, claim: str) -> ClaimStatus:
    return claim_standings(kernel.state)[claim].status

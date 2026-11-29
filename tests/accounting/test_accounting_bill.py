"""Accounting: the bill of a task."""

from __future__ import annotations

from accounting_setup import run

from limonium.accounting import Prices, usage
from limonium.contract import OpType


def test_the_cost_of_a_task_is_the_cost_of_its_calls() -> None:
    episode, ports = run(["x" * 40, "x" * 40 + "z" * 20], ["y" * 8, "y" * 4])
    bill = usage(episode.kernel.entries(), ports.blobs, Prices(uncached=10, output=40))

    assert bill.cost == (100 + 80) + (10 + 50 + 40)


def test_dearer_new_input_makes_a_rewritten_context_dearer() -> None:
    episode, ports = run(["x" * 40, "w" * 40], ["a", "b"])
    entries = episode.kernel.entries()

    assert (
        usage(entries, ports.blobs, Prices(uncached=10)).cost - usage(entries, ports.blobs, Prices(uncached=5)).cost
        == 2 * 10 * 5
    )


def test_the_bill_counts_what_the_task_did() -> None:
    episode, ports = run(
        ["a", "b"], ["<search>company founder</search><open>https://example.org/a</open>", "<search>founder"]
    )
    bill = usage(episode.kernel.entries(), ports.blobs)

    assert (bill.searches, bill.fetches, bill.rejections) == (1, 1, 2)
    assert (bill.reported_tokens_in, bill.reported_tokens_out) == (1_000, 100)
    assert bill.wall_ms == 1_000 + 1_000 + 7 + 3


def test_the_bill_of_a_prefix_is_the_bill_so_far() -> None:
    episode, ports = run(["x" * 40, "x" * 40 + "z" * 20], ["y" * 8, "y" * 4])
    entries = episode.kernel.entries()
    first_call = next(index for index, entry in enumerate(entries) if entry.op.type is OpType.MODEL_CALLED)

    assert usage(entries[: first_call + 1], ports.blobs).calls == usage(entries, ports.blobs).calls[:1]

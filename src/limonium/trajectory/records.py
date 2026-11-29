"""Writing a log out as records: one for every step the policy model was called in."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import cast

from ..accounting import CallCost, Usage
from ..calls import is_policy_call
from ..contract import CanonicalValue, Entry, OpType, canonical_bytes
from ..ports import BlobStore
from ..rewards import StepReward

Record = dict[str, CanonicalValue]


class TrajectoryError(ValueError):
    """A log cannot be written out as asked, or does not show what it is checked against."""


def trajectory(
    entries: Sequence[Entry], blobs: BlobStore, earned: Sequence[StepReward], spent: Usage, branch: str = ""
) -> list[Record]:
    """Return one record for every step of the log ``entries`` that the policy model was called in.

    ``earned`` and ``spent`` are the rewards and the usage computed from the same log. ``branch``
    tells the forks of a task apart: they share its identifier.

    Raises:
        TrajectoryError: if a step has no reward or no cost.
        BlobNotFound: if a context or an output that the log names is not in ``blobs``.
    """
    reward_of = {reward.step: reward for reward in earned}
    cost_of = {call.step: call for call in spent.calls}
    sealed_in = {entry.op.step for entry in entries if entry.op.type is OpType.TASK_SEALED}
    records: list[Record] = []

    for entry in entries:
        step = entry.op.step

        if not is_policy_call(entry):
            continue

        if step not in reward_of or step not in cost_of:
            raise TrajectoryError(f"step {step} has no reward or no cost: compute both from this log")

        records.append(
            {
                "task": entry.op.task,
                "branch": branch,
                "step": step,
                **_exchange(entry, blobs),
                **_earnings(reward_of[step], cost_of[step]),
                "done": step in sealed_in,
            }
        )

    return records


def _exchange(entry: Entry, blobs: BlobStore) -> Record:
    """Return what the model was shown in a step, and what it wrote."""
    body = entry.op.body

    return {
        "model": body["model"],
        "context": blobs.get(cast(str, body["input_blob"])).decode("utf-8"),
        "context_hash": body["input_blob"],
        "output": blobs.get(cast(str, body["output_blob"])).decode("utf-8"),
    }


def _earnings(reward: StepReward, cost: CallCost) -> Record:
    """Return what a step earned, and what it cost."""
    return {
        "reward": reward.reward,
        "terms": dict(reward.terms),
        "quantities": dict(reward.quantities),
        "tokens": {"cached": cost.cached_tokens, "uncached": cost.uncached_tokens, "output": cost.output_tokens},
        "cost": cost.cost,
    }


def jsonl(records: Iterable[Mapping[str, CanonicalValue]]) -> bytes:
    """Return ``records`` as JSON Lines: one record on each line, written the same way wherever it is run."""
    return b"".join(canonical_bytes(record) + b"\n" for record in records)

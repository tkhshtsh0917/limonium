"""Trajectories: a task written out step by step, for whoever trains on it.

A record holds what the model saw in a step, what it wrote, what the step earned and what it cost.
Returns, their normalization and the loss are left to the reader.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import cast

from .accounting import Usage
from .contract import CanonicalValue, Entry, OpType, blob_id, canonical_bytes, fold
from .episode import HARNESS
from .ports import BlobStore, Exhaustion, Renderer, TaskView
from .rewards import StepReward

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
        op, body, step = entry.op, entry.op.body, entry.op.step

        if op.type is not OpType.MODEL_CALLED or body["role"] != "policy":
            continue

        if step not in reward_of or step not in cost_of:
            raise TrajectoryError(f"step {step} has no reward or no cost: compute both from this log")

        reward, cost = reward_of[step], cost_of[step]
        records.append(
            {
                "task": op.task,
                "branch": branch,
                "step": step,
                "model": body["model"],
                "context": blobs.get(cast(str, body["input_blob"])).decode("utf-8"),
                "context_hash": body["input_blob"],
                "output": blobs.get(cast(str, body["output_blob"])).decode("utf-8"),
                "reward": reward.reward,
                "terms": dict(reward.terms),
                "quantities": dict(reward.quantities),
                "tokens": {
                    "cached": cost.cached_tokens,
                    "uncached": cost.uncached_tokens,
                    "output": cost.output_tokens,
                },
                "cost": cost.cost,
                "done": step in sealed_in,
            }
        )

    return records


def jsonl(records: Iterable[Mapping[str, CanonicalValue]]) -> bytes:
    """Return ``records`` as JSON Lines: one record on each line, written the same way wherever it is run."""
    return b"".join(canonical_bytes(record) + b"\n" for record in records)


def check_views(entries: Sequence[Entry], blobs: BlobStore, renderer: Renderer, exhaustion: Exhaustion) -> None:
    """Render every context of the log ``entries`` again from the log before it, and compare it with what was recorded.

    The renderer and the detector must be the ones the task was opened with.

    Raises:
        TrajectoryError: if they are not, or if a context comes out differently.
    """
    opening = fold(entries[:1]).opening
    versions = cast("Mapping[str, str]", opening.versions)
    limits = json.loads(blobs.get(opening.config_hash))["settings"][HARNESS]

    for component, given in (("renderer", renderer.name), ("exhaustion", exhaustion.name)):
        if versions.get(component) != given:
            raise TrajectoryError(f"the task was opened with the {component} {versions.get(component)}, not {given}")

    for position, entry in enumerate(entries):
        if entry.op.type is OpType.VIEW_RENDERED:
            before = entries[:position]
            view = TaskView(fold(before), before, blobs)
            shown = replace(view, exhausted=exhaustion.exhausted(view, entry.op.step, limits["max_steps"]))
            again = renderer.render(shown, cast(int, entry.op.body["budget"]))

            if blob_id(again.text.encode("utf-8")) != entry.op.body["view_hash"]:
                raise TrajectoryError(f"the context of step {entry.op.step} comes out differently when rendered again")

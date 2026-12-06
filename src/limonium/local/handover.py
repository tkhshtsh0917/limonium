"""Handing a task over to another writer: the next epoch, and the writers of an earlier one stopped."""

from __future__ import annotations

from ..ports import ObjectStore
from .errors import StoredTaskError, TaskTakenOver
from .generations import commit, handed_over
from .loading import load_task_from
from .manifest import Manifest


def take_over(store: ObjectStore, name: str) -> int:
    """Hold the task kept under ``name`` in ``store`` as a writer of the next epoch, and return that epoch.

    The task is read back and checked, then its next generation is written with the same log and an
    epoch one higher. From then on, a writer that saves with an earlier epoch stops before it writes
    anything, or at the latest when it would write its next generation.

    Raises:
        StoredTaskError: if no task is kept under ``name``, it does not agree with itself, or another
            writer wrote its next generation in the meantime.
    """
    saved = load_task_from(store, name)
    manifest = handed_over(saved.manifest, saved.entries)
    commit(store, name, manifest)

    return manifest.epoch or 0


def expect_held(manifest: Manifest | None, epoch: int, name: str) -> None:
    """Fail unless the writer of ``epoch`` holds the task whose latest manifest is ``manifest``.

    A task not written yet is held at epoch 0. A manifest of an earlier format names no epoch: it is held at 0.

    Raises:
        TaskTakenOver: if a writer of a later epoch has taken the task over.
        StoredTaskError: if the task is held at an earlier epoch: ``epoch`` was never taken.
        ValueError: if ``epoch`` is not a whole number from 0.
    """
    if type(epoch) is not int or epoch < 0:
        raise ValueError(f"the epoch {epoch!r} is not a whole number from 0")

    held = 0 if manifest is None or manifest.epoch is None else manifest.epoch

    if held > epoch:
        raise TaskTakenOver(f"{name!r} was taken over at epoch {held}; this writer holds epoch {epoch}")

    if held < epoch:
        raise StoredTaskError(f"{name!r} is held at epoch {held}, not {epoch}: take it over first")

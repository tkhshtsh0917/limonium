"""Trajectories: a task written out step by step, for whoever trains on it.

A record holds what the model saw in a step, what it wrote, what the step earned and what it cost.
Returns, their normalization and the loss are left to the reader.
"""

from .records import Record, TrajectoryError, jsonl, trajectory
from .views import check_views

__all__ = ["Record", "TrajectoryError", "check_views", "jsonl", "trajectory"]

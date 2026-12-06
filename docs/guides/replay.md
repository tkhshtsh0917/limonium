# Replay and trajectories

## Replay

`replay(entries, blobs, renderer, exhaustion)` in `limonium.replay` carries a recorded task out again from its log and blobs alone: what the model wrote and what the tools returned are read from the record, and no model or tool is called. It must render the same contexts and arrive at the same state; where it does not, it fails with `ReplayError`.

A task that went on after its process stopped replays the same way: the replay stops where the task stopped, records nothing new, and goes on as the task did. Advice and notes of helpers are given again from the record.

Give it the renderer, the detector of exhausted searches and the extractor the task was opened with; their names are in the `TASK_OPENED` entry.

## Checking contexts

`check_views(entries, blobs, renderer, exhaustion)` in `limonium.trajectory` renders every context of a log again from the log before it and compares it with the context that was recorded. It is the check that a renderer is a function of the log.

## Trajectories

`trajectory(entries, blobs, earned, spent)` returns one record for every step the policy was called in: the context it saw, what it wrote, what the step earned and its terms, and what the step cost. `jsonl(records)` writes them as JSON Lines, the same bytes wherever it is run. Returns, their normalization and the loss are left to whoever trains on them.

```python
spent = usage(episode.kernel.entries(), ports.blobs)
records = trajectory(episode.kernel.entries(), ports.blobs, earned, spent)
Path("task.jsonl").write_bytes(jsonl(records))
```

Forks of a task share its identifier; `branch` tells their records apart.

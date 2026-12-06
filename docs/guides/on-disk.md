# Keep a task on disk

An episode keeps its log wherever its ports say. `limonium.local` keeps a task on disk, so that what a run recorded outlives the process, and so that another process can go on with it.

## While it runs

`RunningTask` keeps a task on disk while it runs: every entry is on disk once it is recorded, and `sync` turns what was recorded since the last sync into the next segment of the task. When the process stops, another one opens the task and goes on with `Episode.resume`. Continuing the [Quickstart](../getting-started/quickstart.md):

```python
import tempfile

from limonium.contract import OpType
from limonium.local import RunningTask, load_task

root = tempfile.mkdtemp()
outputs = iter(
    [
        '<search question="q1">Velmora bridge opened</search>',
        '<note question="q1" as="n1">The Velmora bridge was opened in 1932.'
        "<support>The Velmora bridge was opened in 1932</support></note>"
        '<answer cites="n1">1932</answer>',
    ]
)

with RunningTask(root, "velmora") as running:
    episode = Episode.open(
        task, running.ports(), Harness(search=Archive(), renderer=Ledger())
    )
    context = episode.context()
    episode.step(Completion(text=next(outputs), model="script@1"))
    running.sync()

# The process stops here. Another one opens the task and goes on where it stood.
with RunningTask(root, "velmora") as running:
    episode = Episode.resume(
        running.ports(), Harness(search=Archive(), renderer=Ledger())
    )

    while not episode.done:
        context = episode.context()
        episode.step(Completion(text=next(outputs), model="script@1"))

    running.sync()

saved = load_task(root, "velmora")
print(saved.manifest.generation, saved.manifest.sealed)
print(sum(entry.op.type is OpType.RUN_RESUMED for entry in saved.entries))
```

```text
2 True
1
```

Going on records `RUN_RESUMED`. The step a task stopped in ends there, at whatever point it stopped; here it stopped between steps, so nothing was lost. A replay of the task stops where the task stopped and goes on the same way, so the log stays a record of what happened. A task whose process stopped before its first step began is not resumed: `discard_opening` empties what its opening recorded, and the task is opened again.

`RunningTask(root, name)` holds the task for one writer: a second writer that opens it fails until the first closes it. Its log joins the segments synced so far with the open log, `open.jsonl`, which holds every entry since and is on disk as each entry is recorded (`FileLog`). A sync marks what it does in `sync.json` before it renames the open log, so opening the task again finishes a sync that stopped after the rename. If another writer took the task over since, the open log is kept, but its entries were recorded at an earlier epoch: opening stops with `TaskTakenOver` until `open.jsonl` is moved aside, which drops them. If that writer wrote more entries since, the open log no longer follows the log, and opening stops with `StoredTaskError` ([Files a task is kept in](../reference/files.md)).

## After it ran

`save_task(root, name, entries, blobs)` writes a finished log, with the blobs it needs, as the next generation of the task kept under `name`. Writing it again adds only what is new. `load_task(root, name)` reads it back, checking every segment against its size and digest, the entries against the head and state hash the manifest names, and every blob against its digest; `load_task(root, name, generation)` reads an earlier generation, a prefix of the log. `task_names(root)` lists the tasks kept under a root.

Several tasks share a root, and their blobs are kept once, so tasks that fetched the same documents do not keep copies of them. A root holds the same keys an object storage would, so a task kept here can be copied to a bucket as it is: see [Keep tasks in object storage](object-storage.md) and, for the layout, [Files a task is kept in](../reference/files.md).

![limonium: a deterministic memory harness for information-seeking agents](https://raw.githubusercontent.com/tkhshtsh0917/limonium/main/assets/social-preview.png)

# limonium

[![checks](https://github.com/tkhshtsh0917/limonium/actions/workflows/ci.yml/badge.svg)](https://github.com/tkhshtsh0917/limonium/actions/workflows/ci.yml)
[![docs](https://img.shields.io/badge/docs-tkhshtsh0917.github.io%2Flimonium-7357b8)](https://tkhshtsh0917.github.io/limonium/)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

Deterministic memory harness for information-seeking agents: lossless evidence, an append-only op log, and state you can replay and time-travel.

An agent that searches for information has to keep track of what it has found, what supports it and what is still open. limonium keeps that state outside the model and rebuilds the model's context from it at every step. Whatever a model writes is a proposal: the kernel records what passes its checks, and a quote that supports a claim is anchored to the bytes of a document that was fetched. Rewards and costs are computed from the log afterwards, and any past state and context can be rebuilt without calling a model again.

**Documentation: <https://tkhshtsh0917.github.io/limonium/>**

New to the idea? [How limonium keeps a task](https://tkhshtsh0917.github.io/limonium/concepts/how-it-works/) explains it, and the [Quickstart](https://tkhshtsh0917.github.io/limonium/getting-started/quickstart/) carries a task out in a few lines.

## Install

```bash
pip install "limonium @ git+https://github.com/tkhshtsh0917/limonium.git@v0.3.1"
```

Python 3.11 or later, and nothing else: the core uses the standard library only. `[tokenizers]` adds counting tokens with a model's own tokenizer, and `[s3]` keeping tasks in an S3-compatible bucket. limonium is not on PyPI. Without `@v0.3.1` you get the main branch, which can hold more than the latest version: the [changelog](CHANGELOG.md) says what came with which.

## Usage

### Carry a task out

An episode carries one task forward step by step. It renders a context, you call your model with it, and you hand back what the model wrote. The episode never calls a model itself, so a training loop keeps control of generation. Below, a script stands in for the model:

```python
from limonium import (
    Completion,
    Episode,
    Fetched,
    Harness,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    SystemClock,
    TaskSpec,
)
from limonium.contract import Criteria
from limonium.render import Ledger
from limonium.rewards import Labels, Weights, exact_match, rewards

DOCUMENT = "The Velmora bridge was opened in 1932, after four years of work."


class Archive:
    """A search tool. This one finds the same document whatever it is asked."""

    name = "archive@1"

    def search(self, query: str) -> list[Fetched]:
        return [
            Fetched(
                self.name,
                "https://example.org/bridge",
                "example.org",
                DOCUMENT.encode(),
            )
        ]


# What a model writes, step by step.
# A training loop calls its model with the context instead.
outputs = iter(
    [
        '<search question="q1">Velmora bridge opened</search>',
        '<note question="q1" as="n1">The Velmora bridge was opened in 1932.'
        "<support>The Velmora bridge was opened in 1932</support></note>"
        '<answer cites="n1">1932</answer>',
    ]
)

ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=SystemClock())
task = TaskSpec(
    "task-1",
    "When was the Velmora bridge opened?",
    Criteria(required_tier=0, min_sources=1),
)
episode = Episode.open(task, ports, Harness(search=Archive(), renderer=Ledger()))

while not episode.done:
    context = episode.context()
    episode.step(Completion(text=next(outputs), model="script@1"))

answer = episode.kernel.state.answer
assert answer is not None

weights = Weights(outcome=10, searches=-1)
earned = rewards(
    episode.kernel.entries(),
    ports.blobs,
    weights,
    Labels(grade=exact_match("1932")),
)

print(ports.blobs.get(answer.answer_blob).decode())
print([step.reward for step in earned])
```

```text
1932
[-1, 10]
```

The first step searched, which the weights charge for. The second noted a claim with the words of the document that support it and answered; the answer was committed because the claim it cites could be cited, and it earned the weight of a right answer. More under [Carry a task out](https://tkhshtsh0917.github.io/limonium/guides/episodes/) and [Rewards and costs](https://tkhshtsh0917.github.io/limonium/guides/rewards/).

### Keep it on disk, and go on after a stop

`RunningTask` keeps a task on disk while it runs: every entry is on disk once it is recorded, and `sync` turns what was recorded since into the next segment. When the process stops, another one opens the task and goes on with `Episode.resume`. Continuing the example above:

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

Going on records `RUN_RESUMED`, and a replay of the task stops and goes on the same way. More under [Keep a task on disk](https://tkhshtsh0917.github.io/limonium/guides/on-disk/).

### Keep it in object storage

A task can be kept in any store of objects — a local directory, memory, or an S3-compatible bucket through boto3 — under the same keys. A writer that takes a task over from another machine moves it to the next epoch, and an earlier writer that gave its epoch is stopped; a tag names one generation for good. See [Keep tasks in object storage](https://tkhshtsh0917.github.io/limonium/guides/object-storage/).

## What is in it

| Part | Where |
| --- | --- |
| The contract: canonical JSON, identifiers, the op vocabulary, folding a log into state, the standing of claims, anchoring quotes, with [conformance data](conformance/v0/README.md) | `limonium.contract` |
| The kernel, the single writer of a task's log; stores in memory | `limonium.Kernel`, `limonium.memory` |
| Episodes: contexts, model outputs, proposals, tools, stopping, forks, advisers | `limonium.episode`, `limonium.parse`, `limonium.gates` |
| Renderers: the ledger, and baselines to compare it with | `limonium.render` |
| Rewards and bills, computed from the log | `limonium.rewards`, `limonium.accounting` |
| Replay, and records for training | `limonium.replay`, `limonium.trajectory` |
| A fixed corpus as search and fetch tools | `limonium.corpus` |
| A policy for a model behind `llama-server` | `limonium.llama` |
| Tasks on disk, running tasks, stores of objects, hand-over, tags | `limonium.local` |
| An S3-compatible bucket | `limonium.s3` |

## Status

Early development: every interface may change before 1.0.0. 0.3.1 is the latest version. What is checked and what is not is in [What is verified](https://tkhshtsh0917.github.io/limonium/design/verification/).

| Version | Goal | State |
| --- | --- | --- |
| 0.1.0 | A harness for reinforcement-learning experiments: in-memory operation, branching from any point, rewards computed from the log | Released |
| 0.2.0 | A base for long-lived memory: local persistence, recovery, an archive format for object storage | Released |
| 0.3.0 | Object storage, hand-over between machines, tags | Released |
| Next | Derived tables across tasks, and what searches leave for later tasks | Planned: in 0.3.x if nothing breaks, else in the next version |

## Acknowledgements

Two of the renderers follow published designs: the evolving report of IterResearch, and the free-form belief state of CGDP/PBAI. The [full list](https://tkhshtsh0917.github.io/limonium/about/acknowledgements/) says what comes from where.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).

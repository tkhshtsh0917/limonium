# Quickstart

An episode carries one task forward step by step. It renders a context; you call your model with it and hand back what the model wrote. The episode never calls a model itself, so a training loop keeps control of generation. Below, a script stands in for the model, and a search tool that always finds the same document stands in for a search engine:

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

The first step searched, which the weights charge for. The second noted a claim with the words of the document that support it, and answered. The answer was committed because the claim it cites could be cited, and it earned the weight of a right answer.

## What happened in the log

Every step left ops in the log: the context that was rendered, the call of the model with what it wrote, the search and the source it brought, the claim, the anchored quote and the answer. Nothing about the reward was stored: `rewards` read it off the log for the weights it was given, and other weights give other rewards for the same log.

```python
for entry in episode.kernel.entries():
    print(entry.seq, entry.op.type.value)
```

## Next

- [Carry a task out](../guides/episodes.md): the harness, the renderers, the guide, forking and advisers.
- [Rewards and costs](../guides/rewards.md): the terms of a reward and the bill of a run.
- [Keep a task on disk](../guides/on-disk.md): go on with a task after its process stops.

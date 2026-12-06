# limonium

A deterministic memory harness for agents that search for information: lossless evidence, an append-only op log, and state you can replay and time-travel.

An agent that searches has to keep track of what it found, what supports it and what is still open. limonium keeps that state outside the model, in a log that only it writes, and rebuilds the model's context from it at every step. Whatever a model writes is a proposal; the kernel records what passes its checks. A quote that supports a claim is anchored to bytes of a document that was fetched, so a recorded link always points at text that exists.

## Where to start

| You want to | Read |
| --- | --- |
| see what the harness is for | [How limonium keeps a task](concepts/how-it-works.md) |
| install it | [Install](getting-started/install.md) |
| carry a task out with a scripted model in a few lines | [Quickstart](getting-started/quickstart.md) |
| drive your own model, or a training loop | [Carry a task out](guides/episodes.md), [Drive a model behind llama-server](guides/llama.md) |
| reward and bill a run | [Rewards and costs](guides/rewards.md) |
| keep a task after the process ends, and go on with it | [Keep a task on disk](guides/on-disk.md) |
| keep tasks in S3 or another object storage, and move them between machines | [Keep tasks in object storage](guides/object-storage.md) |
| look up a name | [Python API](reference/api/index.md), [Glossary](concepts/glossary.md) |

## What it promises

- **Two sources of truth.** The bytes that were fetched, kept as content-addressed blobs, and an append-only log of ops. Everything else is derived and can be computed again.
- **Models propose, the kernel commits.** What a model writes is parsed into proposals; the kernel records those that pass its checks and records the rest as rejected.
- **Record and replay.** Model outputs and tool results are in the log, so any past state and any past context can be rebuilt without calling a model or a tool again.
- **Status is derived.** Whether a claim is supported is computed from the recorded links and judgments. A model cannot mark its own claim as verified.
- **Costs are counted, never stored.** Tokens, calls and time are recorded as ops; rewards and bills are computed from the log for any weights and prices, after the fact.

## Status

Early development: the interfaces may change with any version before 1.0.0. 0.3.1 is the latest version: 0.3.0 brought keeping tasks in object storage, and 0.3.1 fixes how a running task is taken over. What is checked and what is not is in [What is verified](design/verification.md), and what changed in each version in the [changelog](about/changelog.md).

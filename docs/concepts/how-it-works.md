# How limonium keeps a task

A task is one question that an agent researches: it searches, reads, notes claims with the words of the documents that support them, and answers. limonium holds what the task has established while the model works, and shows it back to the model.

## Two sources of truth

Everything about a task follows from two things:

- **the blobs**: every byte string the task brought in or produced — fetched documents, the text extracted from them, contexts, model outputs — kept once under the SHA-256 digest of its content;
- **the log**: one entry per op, in order, each in exactly one canonical byte form. An op says what happened: a source was fetched, a claim was noted, a link from a quote to a claim was anchored, a model was called, an answer was committed.

The state of a task — its questions, claims, links, judgments and answer — is the fold of its log. Indexes, the standing of claims and the context shown to a model are computed from the state, and can be computed again at any position of the log.

## Models propose, the kernel commits

The kernel is the only writer of a task's log. A model never writes: its output is parsed into proposals (`<search>`, `<note>`, `<answer>` and the rest of the format the [guide](../guides/episodes.md#the-guide) teaches), and each proposal is passed to the kernel. The kernel checks it against the invariants of the log and either commits an op or records that the proposal was rejected, and why. A model that cites a claim nobody supported, or quotes words no document holds, leaves a rejection in the log, not a fact.

A quote is anchored to a byte span of the text it came from: byte for byte first, then after normalizing both sides, never approximately. A link from a claim to its support therefore always points at text that exists in a blob.

## Record and replay

A model call is recorded with the model's name, the digest of its parameters, the context it was given and what it wrote, both as blobs; a tool's result is recorded as a source with its bytes. Carrying the log out again through a fresh episode, without the model and without the tools, must arrive at the same state and render the same contexts: that is what makes the log a record of the task and not only of its outcome. See [Replay and trajectories](../guides/replay.md).

## Status is derived

Whether a claim is supported, contested, refuted or stale is derived from the links and judgments in the state, under the criteria the task was opened with (`Criteria`: the tier a verdict needs, and how many independent sites a citable claim needs). An answer is committed only when what it cites can be cited. A model cannot declare its own claim verified.

## Every mechanism can be compared

Tokens, calls and wall time are recorded with the ops that spent them. Rewards and costs are computed from the log afterwards, for any weights and prices, so two ways of running a task — two renderers, a stopping rule on or off — can be compared at an equal budget on the same log. A log says which renderer made each context, the guide included in its name, and which versions opened the task.

## Where a task is kept

An episode keeps its log and blobs wherever its ports say: in memory, in a file on disk while it runs (`RunningTask`), or as segments and manifests in a store of objects — a local directory or an S3-compatible bucket, under the same keys. A writer that takes a task over from another moves it to the next epoch, and the earlier writer is stopped. See [Keep a task on disk](../guides/on-disk.md) and [Keep tasks in object storage](../guides/object-storage.md).

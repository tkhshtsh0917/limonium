# limonium

Deterministic memory harness for information-seeking agents: lossless evidence, an append-only op log, and state you can replay and time-travel.

## Status

Early development. 0.2.2 is the latest version, and every interface may still change.

| Version | Goal | State |
| --- | --- | --- |
| 0.1.0 | A harness for reinforcement-learning experiments: in-memory operation, branching from any point, rewards computed from the log | Released |
| 0.2.0 | A base for long-lived memory: local persistence, recovery, an archive format for object storage | Released |

What 0.2.2 holds is listed under [What is implemented](#what-is-implemented), and [Usage](#usage) shows how to run it. [Idea](#idea) describes the design the project is working towards.

What each version holds, and what is known not to work in it, is in the [changelog](CHANGELOG.md).

## Idea

An agent that searches for information has to keep track of what it has found, what supports it and what is still open. limonium keeps that state outside the model and rebuilds the model's context from it at every step.

- **Two sources of truth.** The text that was fetched, stored as content-addressed blobs, and an append-only log of ops that records what happened. Everything else — claim status, indexes, the rendered context — is derived and can be recomputed.
- **Models propose, the kernel commits.** A model's output is parsed into proposals. The kernel records only those that pass its checks. A model quotes the passage that supports a claim; the kernel resolves the quote to a byte range in the stored text, so a recorded link always points at text that exists.
- **Record and replay.** Model outputs are stored with the model version and the hash of the input. Rebuilding state replays the record and never calls a model again, so any past state and context can be reproduced.
- **Status is derived.** Whether a claim is supported is computed from the recorded links and judgments. A model cannot mark its own claim as verified.
- **Every mechanism can be switched off.** Tokens, calls and time are recorded as ops, so variants can be compared at an equal budget on the same log.

## Usage

limonium is installed from this repository; it is not published to a package index. It needs Python 3.11 or later and nothing else.

```bash
pip install "limonium @ git+https://github.com/tkhshtsh0917/limonium.git@v0.2.2"
```

This installs 0.2.2. The README on the main branch describes what is there now, which can be newer: the [changelog](CHANGELOG.md) says what came with which version.

Counting tokens with a model's own tokenizer needs the extra: write `limonium[tokenizers]` in place of `limonium`.

An episode carries one task forward step by step. It renders a context, you call your model with it, and you hand back what the model wrote. The episode never calls a model itself, so a training loop keeps control of generation. Below, a script stands in for the model:

```python
from limonium import Completion, Episode, Fetched, Harness, MemoryBlobStore, MemoryLog, Ports, SystemClock, TaskSpec
from limonium.contract import Criteria
from limonium.render import Ledger
from limonium.rewards import Labels, Weights, exact_match, rewards

DOCUMENT = "The Velmora bridge was opened in 1932, after four years of work."


class Archive:
    """A search tool. This one finds the same document whatever it is asked."""

    name = "archive@1"

    def search(self, query: str) -> list[Fetched]:
        return [Fetched(self.name, "https://example.org/bridge", "example.org", DOCUMENT.encode())]


# What a model writes, step by step. A training loop calls its model with the context instead.
outputs = iter(
    [
        '<search question="q1">Velmora bridge opened</search>',
        '<note question="q1" as="n1">The Velmora bridge was opened in 1932.'
        "<support>The Velmora bridge was opened in 1932</support></note>"
        '<answer cites="n1">1932</answer>',
    ]
)

ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=SystemClock())
task = TaskSpec("task-1", "When was the Velmora bridge opened?", Criteria(required_tier=0, min_sources=1))
episode = Episode.open(task, ports, Harness(search=Archive(), renderer=Ledger()))

while not episode.done:
    context = episode.context()
    episode.step(Completion(text=next(outputs), model="script@1"))

answer = episode.kernel.state.answer
assert answer is not None

weights = Weights(outcome=10, searches=-1)
earned = rewards(episode.kernel.entries(), ports.blobs, weights, Labels(grade=exact_match("1932")))

print(ports.blobs.get(answer.answer_blob).decode())
print([step.reward for step in earned])
```

```text
1932
[-1, 10]
```

The first step searched, which the weights charge for. The second noted a claim with the words of the document that support it and answered; the answer was committed because the claim it cites could be cited, and it earned the weight of a right answer.

- Every context opens with a guide to the format a model writes in. The same text is given by `guide` in `limonium.render`. A renderer can show another guide instead, given as text (`TextGuide`), or none (`NO_GUIDE`); its name then says which.
- `episode.fork()` returns an episode that continues from the same point on its own, so several continuations can be tried from one state.
- Nothing about a reward or a cost is stored: `limonium.rewards` and `limonium.accounting` compute them from the log, for any weights and prices, after the fact.
- `limonium.trajectory` writes a task out as JSON Lines, one record for every step. `limonium.replay` carries a recorded task out again from its log, without the model and without the tools.
- `limonium.local` writes a task to a directory and reads it back, so that what a run recorded outlives the process. It also keeps a task on disk while it runs, as [the next section](#keeping-a-task-on-disk) shows.
- `limonium.corpus` turns a fixed set of documents into a search tool and a fetch tool.
- `carry_out` in `limonium.episode` gives a policy the context of each step until the episode ends. `limonium.llama` is such a policy for a model behind a server compatible with llama.cpp's `llama-server`.

## Keeping a task on disk

An episode keeps its log wherever its ports say. `RunningTask` keeps it on disk while it runs: every entry is on disk once it is recorded, and `sync` turns what was recorded since the last sync into the next segment of the task. When the process stops, another one opens the task and goes on with `Episode.resume`. Continuing the example above:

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
    episode = Episode.open(task, running.ports(), Harness(search=Archive(), renderer=Ledger()))
    context = episode.context()
    episode.step(Completion(text=next(outputs), model="script@1"))
    running.sync()

# The process stops here. Another one opens the task and goes on where it stood.
with RunningTask(root, "velmora") as running:
    episode = Episode.resume(running.ports(), Harness(search=Archive(), renderer=Ledger()))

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

## What is implemented

- The project scaffold: a locked development environment, local checks and CI.
- The foundations of the contract: canonical JSON, digests, text normalization and identifiers.
- The vocabulary of ops as a table, ops that are checked against it when they are built, and log entries with exactly one byte form.
- Folding a log into the state of its task, with the invariants every recorded op satisfies; a log that breaks one is rejected with the name of the invariant.
- The standing of claims and questions, derived from the state under the criteria the task was opened with: which claims are supported, contested, refuted or stale, and which may be cited.
- Anchoring a quote to a byte span of the stored text: byte for byte first, then after normalizing both sides, never approximately.
- The kernel, the single writer of a task's log: it commits ops, records rejected proposals, stores fetched sources with their text, anchors quotes, and forks a task at any point. In-memory stores for logs and blobs.
- Episodes: a task carried forward step by step. The episode renders a context, takes a model's output as text, reads the proposals in it (`tags@2`), calls the search and fetch tools, and ends with an answer whose citations are citable, or without one when the steps run out. It never calls a model itself, and it can be forked at any point.
- Stopping: an answer is committed when what it cites can be cited. It waits, at most twice and never at the last step, while a part the task was opened with is still pending, or while a claim is contested on a question the answer rests on. A detector finds the questions whose search has run dry — by comparing what their last searches brought with what searching brings the task, or by a plain window — and those hold an answer back no longer.
- The renderer `append_only@3`, the plain baseline: the guide, the question with the parts it was opened with, and the whole history in order, with the oldest steps left out when the budget is exceeded, and the documents of the last step cut down when that step alone exceeds it.
- The renderer `evolving_report@1`, a baseline after IterResearch: the model rewrites a report of what it found in every step, and the context holds only the question, its latest report, the numbers of the claims that can be cited and its last step. The report is written as `<report>` in the output, which the parser does not read.
- The renderer `belief_freeform@1`, a baseline after free-form belief states: another model, the writer, writes notes on the task after every step, and the context holds only the question, the latest notes, the numbers of the claims that can be cited and the last step. The writer's calls are recorded and billed like those of advisers, and a replay gives its notes again.
- The renderer `ledger@2`: the context shows where the task stands — what is settled, what is open with its claims and quotes, what was searched for — and only the last step as it happened. Quotes are chosen within a budget, long documents are shown around the words that were searched for, and the settled part is rewritten only when carrying it on has cost as much as a rewrite would. Each of these choices has a plain alternative to compare it with, and every context can be rendered again from the log.
- Advice: a harness can have advisers, models outside the policy that are asked about every answer the policy gives and every search it issues. What they say is recorded as calls of a helper that state their purpose, such as `advice.stop`; it is not shown to the policy and changes nothing else, and a replay gives it again. Calls of other models that whoever drives an episode makes, such as a scorer of candidate searches, are recorded the same way, for purposes of the driver's own (`Episode.record_helper`).
- Accounting: what a task cost, computed from its log. A model call is charged by what its context shares with the context before it, so the cost of rewriting a context shows up in the bill. A second bill takes the tokens as the side that ran the model reported them, for setups whose cache does not keep that promise. Calls of other models, such as advisers, are billed apart from the policy's and counted in the total.
- Counting tokens with a model's own tokenizer file, as the optional extra `limonium[tokenizers]`. The estimate used by default needs nothing, and is off by a different amount for prose than for markup.
- Rewards: what each step earned, computed from the log as a weighted sum of terms — the grade of the answer, known evidence that comes to be quoted, how far the task moved forward, cost, searches, repeated searches, and stops that were turned down. A weight of zero switches a term off, and the rewards of a prefix of a log are the first rewards of the whole log.
- Guides: every renderer opens a context with the standard guide to the output format, with another guide given as text, or with none. A renderer that does not show the standard guide adds the guide's name to its own, so a log tells which guide its contexts began with.
- Every renderer shows what the model wrote before without its thinking, as the parser read it, so a context is the same whatever the model's template opened its turn with. A renderer given `past=PastOutput.AS_WRITTEN` shows it as written, under its former version (`append_only@2`, `ledger@1`, `evolving_report@0`, `belief_freeform@0`).
- Trajectories: a task written out as JSON Lines, one record for every step, with the context, the model's output, the reward and its terms, and the cost. The contexts of a log can be rendered again from the log and checked against what was recorded.
- A fixed corpus as tools: a search ranked by BM25 in the full-text index of SQLite that comes with Python, with words or with trigrams for languages such as Japanese, and a fetch by URL. The search is deterministic for a given version of SQLite, which its name records. A document may carry the title of its page, which the search indexes apart from the text, so a document is found by the name of its page even where its text does not say it.
- A policy for a model behind a server compatible with llama.cpp's `llama-server`, with the standard library only. The server applies its chat template; the opening that the template writes of the model's turn, such as `<think>`, is put back in front of the output; the tokens read from the server's cache are those it evaluated less those it computed anew.
- Replay: a recorded task is carried out again from its log and blobs alone, without a model and without the tools, and must arrive at the same state and the same contexts.
- Tasks on local disk: a task is written to a directory under a name its writer gives, with its blobs kept once for all tasks under the same root, and read back with every part checked against its manifest. Writing a task again adds only what is new, as the next generation.
- Running tasks on disk: a log kept in a file with every entry synced as it is recorded (`FileLog`), and a task held by one writer that joins the segments synced so far with that file, turns the file into the next segment by renaming it, and finishes a sync that stopped half way (`RunningTask`).
- Going on after a process stopped: an episode takes a task from what its log holds (`Episode.resume`), records that it went on, finishes recording a fetched source it stopped in, and ends the step it stopped in. A replay of such a task stops where the task stopped and arrives at the same log.
- The head of a log, defined by the contract: one digest for the entries of a log up to a position, carried on from any position with the later entries alone. A manifest names the head of its log and of every segment, so a reader can say which segment does not continue the one before it.
- [Conformance data](conformance/v0/README.md) that pins the contract down for implementations in other languages: the vocabulary, logs with the state they establish, logs that must be rejected, and anchoring vectors.

## Development

Install [mise](https://mise.jdx.dev/getting-started.html), then:

```bash
git clone https://github.com/tkhshtsh0917/limonium.git
cd limonium

mise trust
mise install
mise run setup
mise run check
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the project settings and the rules for changes.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).

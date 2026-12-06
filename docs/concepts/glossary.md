# Glossary

| Term | Meaning |
| --- | --- |
| task | One question researched from opening to answer, kept as one log and its blobs |
| op, entry | What happened, of one type from the vocabulary; an entry is an op with its position and time |
| log | The entries of one task, in order, appended by the kernel only |
| blob | A byte string kept under the SHA-256 digest of its content |
| state | The fold of a log: questions, claims, links, judgments, answer |
| kernel | The single writer of a task's log (`Kernel`) |
| episode | A task carried forward step by step: context, model output, proposals, tools (`Episode`) |
| harness | What an episode is run with: tools, renderer, step limit, budget, advisers (`Harness`) |
| policy | The model whose output carries the task forward; limonium never calls it itself |
| proposal | What the parser reads from a model's output, before the kernel commits or rejects it |
| claim, quote, link | A statement in the model's words; the words of a document that support or refute it; the anchored connection between them |
| citable | A claim whose support meets the task's criteria, so an answer may rest on it |
| renderer | How a task is shown to a model; its name and version are recorded with every context |
| guide | The text at the start of a context that teaches the output format |
| adviser, helper | A model called beside the policy, whose calls are recorded with their purpose |
| exhausted | A question whose searches have stopped bringing anything new |
| segment | A run of entries of a log, kept as one object |
| manifest, generation | What one generation of a kept task consists of: its segments, blobs, head and state hash. Each save adds a generation |
| epoch | The count of writers that have held a kept task; a writer of an earlier epoch is stopped |
| tag | A name for one generation of a task, written once |
| store of objects | Byte strings under keys (`ObjectStore`): in memory, a local directory or a bucket |

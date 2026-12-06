# Python API

The reference is generated from the docstrings. Each docstring states what the object is responsible for, what it takes and returns, and when it fails.

| Package | What it holds | Extra |
| --- | --- | --- |
| [`limonium`](limonium.md) | the names most often needed: `Episode`, `Harness`, `TaskSpec`, `Completion`, the ports and the stores in memory | |
| [`limonium.contract`](contract.md) | canonical JSON, identifiers, the op vocabulary, folding a log into state, the standing of claims, anchoring quotes | |
| [`limonium.kernel`](kernel.md) | `Kernel`, the single writer of a task's log, and `Ports` | |
| [`limonium.episode`](episode.md) | `Episode`, `Harness`, advisers, `carry_out` | |
| [`limonium.render`](render.md) | the renderers and the guides | |
| [`limonium.parse`](parse.md) | the parser `tags@2`: from a model's output to proposals | |
| [`limonium.gates`](gates.md) | progress, exhausted searches, what holds an answer back | |
| [`limonium.rewards`](rewards.md) | rewards computed from a log | |
| [`limonium.accounting`](accounting.md) | bills computed from a log; requests and bytes of a store of objects | |
| [`limonium.calls`](calls.md) | the calls of the policy and of helpers in a log | |
| [`limonium.trajectory`](trajectory.md) | records for training, and checking contexts against a log | |
| [`limonium.replay`](replay.md) | carrying a recorded task out again | |
| [`limonium.corpus`](corpus.md) | a fixed corpus as a search tool and a fetch tool | |
| [`limonium.llama`](llama.md) | a policy for a model behind `llama-server` | |
| [`limonium.local`](local.md) | tasks in a store of objects or on disk, running tasks, hand-over and tags | |
| [`limonium.s3`](s3.md) | a store of objects in an S3-compatible bucket | `s3` |
| [`limonium.ports`](ports.md) | the interfaces the kernel and the episode need from outside | |

`limonium.counters.TokenizerCount` counts tokens with a model's own tokenizer file and needs the `tokenizers` extra.

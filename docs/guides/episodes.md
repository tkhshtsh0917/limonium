# Carry a task out

An `Episode` stands between a model and the kernel. At every step it renders a context; whoever drives it calls a model with that context and hands back what the model wrote as a `Completion`. The episode reads the proposals in it, calls the tools a proposal asks for, and passes each proposal to the kernel. It never calls a model: a training loop keeps control of generation.

```python
episode = Episode.open(task, ports, harness)

while not episode.done:
    text = my_model(episode.context())  # your call of your model
    episode.step(Completion(text=text, model="my-model@1"))
```

`carry_out(episode, policy)` in `limonium.episode` is the same loop for a policy that takes a context and returns a `Completion`, such as [`ServerPolicy`](llama.md).

## Opening a task

`TaskSpec` holds what a task is opened with: its identifier, the question, the `Criteria` an answer must meet, a seed, the quote limits, settings to record, and the `parts` of the question, which are opened as questions of their own. `Criteria(required_tier, min_sources)` says which verdicts count and from how many independent sites a claim needs support before it can be cited.

`Ports` say where the task is kept and what time it is: a `Log`, a `BlobStore` and a `Clock`. `MemoryLog`, `MemoryBlobStore` and `SystemClock` keep everything in memory; `ManualClock` moves only when told to, for tests; [`RunningTask`](on-disk.md) keeps the log on disk.

## The harness

`Harness` is what an episode is run with:

| Field | What it decides | Default |
| --- | --- | --- |
| `search` | the search tool: `name` and `search(query) -> list[Fetched]` | required |
| `renderer` | how the task is shown to the model | required |
| `fetch` | the tool that fetches a URL for `<open>` | none: `<open>` is rejected |
| `max_steps` | steps before the task ends without an answer | 16 |
| `context_tokens` | the budget of a context | 8000 |
| `max_vetoes` | how often an answer may be held back | 2 |
| `exhaustion` | how a question whose searches have run dry is found (`RateDetection`, `WindowDetection`, `NoDetection`) | `RateDetection()` |
| `advisers` | models asked about answers and searches, whose advice is recorded only | none |
| `state_writer` | a model that writes notes on the task after each step, for `BeliefFreeform` | none |
| `repeats` | whether a search issued before is carried out again or turned down | carried out |
| `quote_repeats` | whether a quote that is not found again for the same claim is told so | same reason |

## Renderers

A renderer decides what the model sees. Its name and version are recorded with every context, so a log says how each context was made.

| Renderer | Shows | Name |
| --- | --- | --- |
| `Ledger` | where the task stands: what is settled, what is open with its claims and quotes, what was searched for, and only the last step as it happened | `ledger@2` |
| `AppendOnly` | the whole history in order, dropping the oldest steps when the budget is exceeded | `append_only@3` |
| `EvolvingReport` | the question, the model's latest report of what it found, the citable claims and the last step | `evolving_report@1` |
| `BeliefFreeform` | the question, the latest notes another model wrote on the task, the citable claims and the last step | `belief_freeform@1` |

`Ledger` chooses quotes within the budget (`Selection.GREEDY` or `RANKED`), shows long documents around the words that were searched for, and rewrites the settled part only when carrying it on has cost as much as a rewrite would (`Rewrite.BREAK_EVEN`; `NEVER` and `ALWAYS` are the plain alternatives). Every renderer shows what the model wrote before without its thinking, as the parser read it; `past=PastOutput.AS_WRITTEN` shows it as written, under the former version of the renderer.

## The guide

Every context opens with a guide to the format a model writes in: `<search>`, `<open>`, `<note>` with `<support>` or `<refute>`, `<question>`, `<close>`, `<retract>`, `<hypothesis>`, `<dead_end>` and `<answer>`. `guide(limits)` in `limonium.render` returns the standard text. A renderer can show another guide instead, given as text (`TextGuide(name, template)`), or none (`NO_GUIDE`); its recorded name then says which.

## When a task ends

A task ends when an answer is committed or the steps run out. An answer is committed when every claim it cites can be cited. It waits, at most `max_vetoes` times and never at the last step, while a part of the question is still open or a claim it rests on is contested; a question whose searches have run dry holds it back no longer. Every hold is recorded (`STOP_VETOED`).

## Forking

`episode.fork()` returns an episode that continues from the same point on its own, with the same tools, so several continuations can be tried from one state. The kernel forks the log; blobs are shared, since they never change.

## Advisers and helpers

Advisers are models outside the policy. A `StopAdviser` is asked about every answer the policy gives, a `SearchAdviser` about every search it issues (`Harness(advisers=Advisers(stop=..., search=...))`). What they say is recorded as a call of a helper with its purpose, such as `advice.stop`, and changes nothing else; a replay gives it again. Calls that whoever drives the episode makes of other models, such as a scorer of candidate searches, are recorded the same way with `episode.record_helper(purpose, advice, name)`.

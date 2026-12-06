# Rewards and costs

Nothing about a reward or a cost is stored. Both are computed from the log afterwards, for whatever weights and prices you give, so the same run can be scored and billed in several ways, and two runs can be compared at an equal budget.

## Rewards

`rewards(entries, blobs, weights, labels)` in `limonium.rewards` returns one `StepReward` for every step the policy model was called in: the quantity of every term, each quantity times its weight, and their sum.

| Weight | What one unit is |
| --- | --- |
| `outcome` | a point of the grade of the committed answer |
| `evidence` | a source of the known evidence that comes to be quoted |
| `progress` | a point the task moves forward |
| `cost` | a unit of what the model call cost |
| `searches` | a search |
| `repeated_searches` | a search for a query issued before |
| `vetoed_stops` | a request to stop that was turned down |

A weight of 0 turns a term off; a term that should cost gets a negative weight. `Labels` says what is known from outside the log: `grade` gives the answer a number of points (`exact_match("1932")` gives 1 to an answer equal to it once both are normalized, and 0 otherwise), and `evidence` holds the URLs of the sources known to bear on the task.

What a step earned depends on the log up to the end of that step only: the rewards of a prefix of a log are the first rewards of the whole log.

```python
weights = Weights(outcome=10, searches=-1)
earned = rewards(
    episode.kernel.entries(),
    ports.blobs,
    weights,
    Labels(grade=exact_match("1932")),
)
print([step.reward for step in earned])
```

## Costs

`usage(entries, blobs, prices)` in `limonium.accounting` bills a log. A model call is charged by what its context shares with the context of the call before it: the part they share from the start is read from the cache, the rest is new input. A context that grows by appending is cheap; one that changes near its start is paid for in full, so the cost of rewriting a context shows up in the bill.

`Prices(uncached=10, output=40)` gives the price of a new input token and of an output token in units of a token read from the cache. Tokens are counted with the task's own counter: `ByteEstimate` by default (a token for every four bytes of UTF-8), or a model's own tokenizer with `TokenizerCount` from the `tokenizers` extra.

`Usage.cost` is the cost of the policy's calls; `Usage.total_cost` adds the calls of other models, such as advisers. Not every way of running a model reads from its cache all that two contexts share: `reported_usage` is the bill with the tokens as the server reported them. Where two ways of running a task are compared, both bills are worth reporting.

The requests and bytes of keeping tasks in a store of objects are counted apart, as they happen: see [Keep tasks in object storage](object-storage.md#counting-requests-and-bytes).

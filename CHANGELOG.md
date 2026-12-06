# Changelog

What each version holds, the names a log records for what wrote it, and what is known not to work yet. Before 1.0.0, any version may change any interface.

## Unreleased

### Fixed

- `CorpusSearch` answers threads that share it one at a time. Its one SQLite connection was used by them at once, and a search could fail or return the documents of another thread's query, with nothing raised. Searches that should run side by side need one `CorpusSearch` each, built from the same documents.

## 0.3.1 (2026-12-06)

A running task that was taken over stops when it is opened again, instead of going on with its open log; and syncs that fail or lose to another writer leave its files and entries as they were.

### Changed

- A running task that was taken over no longer goes on with its open log. It adds each epoch it opens at to `writer.lock`, a line for each, and opening it again stops with `TaskTakenOver` when the open log holds entries recorded at an earlier epoch than the latest generation; moving `open.jsonl` aside drops them. If the writer that took the task over wrote more entries since, opening stops with `StoredTaskError` as in 0.3.0 when the open log holds entries; a sync that had stopped after its rename has no open log left, and the task opens after that writer's generation with the sync's segment left unread. A lock that holds no epoch it can read, as one written by 0.3.0 or a root copied without its lock, is not checked; a root opened by 0.3.1 should not be gone on with by 0.3.0, which leaves an older epoch in the lock.

### Fixed

- A sync that lost to another writer, or stopped after its rename while another writer wrote a generation with the same entries, copies its segment back to the open log instead of renaming it. A writer that came to name that segment in the meantime found it gone, and its generation could not be read. A sync that loses to a writer of the same segment leaves the entries to that writer's generation, which the notes of 0.3.0 left out when they said that the open log is kept.
- `S3ObjectStore` counts a read or a page of a listing that the store answered with an error, and no longer counts a `HeadObject` that got no answer. `DirectoryObjectStore.get` takes the size of the file it opened, not of what the path names by then.
- A `RunningTask` whose sync failed takes nothing more: `append`, `sync` and `discard_opening` raise `StoredTaskError` until the task is closed and opened again. Its open log could have become a segment by then, and an entry added to it went into a segment that a generation names, or was lost when the task was opened again.

## 0.3.0 (2026-12-06)

Tasks kept in object storage: in any store of objects under the same keys, in an S3-compatible bucket, handed over between machines by epochs, and named at a point by tags.

### Added

- `ObjectStore`: objects under keys, as an object storage keeps them. `put_new` writes a key only if it is new, and of writers that race for the same key exactly one succeeds; `put` replaces; `get` reads a range; `keys` lists by prefix. Keys follow one rule everywhere (`object_key`, with `MAX_KEY` characters at most; `object_range` reads a range as every store does). `MemoryObjectStore` keeps objects in memory, and `limonium.local.DirectoryObjectStore` keeps each key as a file under a root, written whole.
- `limonium.local.save_task_to`, `load_task_from` and `task_names_in` write, read and list tasks in any `ObjectStore`, under the same keys and in the same bytes as on local disk. `save_task` and `load_task` now do their work through a `DirectoryObjectStore` of the root; what they write is unchanged. `ObjectBlobStore` keeps blobs in an `ObjectStore`.
- `limonium.local.take_over` hands a task in a store to a writer of the next epoch: it writes the next generation with the same log and an epoch one higher, and returns that epoch. `save_task_to(..., epoch=...)` stops a writer of an earlier epoch with `TaskTakenOver` (a `StoredTaskError`), before it writes anything or, when the task was taken over while it wrote, at its commit.
- Tags: `limonium.local.tag_task` names one generation of a task in a store (`tags/{tag}.json`, written once, so the same name always names the same point), and `load_tagged` reads that generation back, refusing it if its manifest is no longer the one that was tagged. `tagged` and `tag_names` read tags; a tag is written in the format `TAG_FORMAT` (`limonium-tag@1`).
- `limonium.s3.S3ObjectStore` keeps tasks in a bucket of an S3-compatible storage, below a prefix, through a boto3 client: the optional extra `limonium[s3]`. A key is written only if it is new with `If-None-Match: *`, or with `x-goog-if-generation-match: 0` for Google Cloud Storage (`Dialect.GCS`, whose header goes on those writes alone, so the client can be shared); a write that meets another under way (HTTP 409) is sent again. Opening the store checks that it keeps that condition, writing the key `PROBE` (`limonium/probe`) twice, and refuses one that does not (`UnsupportedStore`). `scripts/check_put_new.py` races writers for new keys on any S3-compatible server. The tests run against moto; that racing writes of one new key leave exactly one winner is for a real store to show.
- `limonium.accounting.StoreCounts` counts what keeping tasks cost in a store of objects: requests by kind, and the bytes sent and received (`as_dict` reads them as plain values). `CountedObjectStore` counts the calls to any store, failed or not; `S3ObjectStore(counts=...)` counts the requests it sends by the names of their S3 operations: every write, answered or not, each write sent again after a conflict included, and every read and page of a listing that was answered. The retries of botocore itself are not counted.
- A documentation site, built with Zensical from `docs/` and the docstrings, and published on GitHub Pages: concepts, guides, the files a task is kept in, the Python API, and what is verified. The examples that show their output are run by the tests. The README is shorter, and points to it.

### Changed

- Tasks on disk are written in the format `limonium-task@3`: a manifest names the `epoch` of the writer that wrote it, which counts the writers that have held the task: a new task starts at epoch 0, and `take_over` moves it to the next. Tasks written as `limonium-task@2` (`FORMAT_WITHOUT_EPOCH`) or `limonium-task@1` are still read, with no epoch (None); continuing one writes the next generation in the new format, at epoch 0.
- `DirectoryBlobStore` is an `ObjectBlobStore` over a `DirectoryObjectStore`, and `SavedTask.blobs` is an `ObjectBlobStore`. A manifest that names a segment by something that is not a key, such as a path that leaves the task, is refused instead of followed.
- The key of a segment names the start of the digest of its bytes (`log/{first}-{last}.{sha256[:16]}.jsonl`), so that two writers who write the same entries differently never write under one key. Tasks whose segments are named as before are still read and continued.
- A running task leaves `sync.json` beside its open log while it syncs, naming the segment the open log becomes. Opening the task finishes only that sync: it writes the next generation if none was written since, and makes the segment the open log again if another writer wrote one with the same entries, as `take_over` does. A sync that loses to another writer leaves the open log as it was. A segment no manifest names is otherwise left unread, where it once was taken for the open log of a stopped sync and could stop the opening. Tasks last written as `limonium-task@2` or before are finished as before.

### Known limits

- Only a writer that gives its `epoch` to `save_task_to` is stopped when its task is taken over. `save_task`, `save_task_to` without an epoch, and a `RunningTask` write at the epoch the task is held at, and `take_over` does not wait for the lock of a running task: take a task over when its writer is gone. A running task goes on with its open log after a take over. If another writer wrote more entries while a sync had stopped, or a task last written by 0.2.x stopped in a sync and was taken over, the entries of that open log are left unread in a segment no manifest names; if the open log was kept, the running task does not open until it is moved aside.
- If the answer to a conditional write is lost and botocore sends it again, an `S3ObjectStore` reports the write it made as refused. Saving again finds the generation; a `take_over` or `tag_task` that failed so can be checked by reading the task or the tag.
- Amazon S3, Cloudflare R2 and Google Cloud Storage were not tested themselves; racing conditional writes were checked on SeaweedFS.

## 0.2.2 (2026-12-05)

### Added

- A `Document` may carry the `title` of the page it comes from. When a corpus has titles, `CorpusSearch` indexes them as a column of their own, weighed against the text by `title_weight` (1 unless given), so that a document is found by the name of its page even where its text does not say it. Only the text is returned and quoted. A corpus without titles is indexed, ranked and named as before.
- `Harness.quote_repeats`: with `QuoteRepeats.TOLD_AGAIN`, a quote that is not found, when the same quote for the same claim was not found before, is rejected for the reason `quote_not_found_again`, and the context says what to do next. The quote is always looked for again, since a document fetched since may hold it. By default (`QuoteRepeats.SAME_REASON`) it is rejected for `quote_not_found` as before. A harness that tells repeats so names the setting in the settings of its task, and a replay reads it back.

### Changed

- Every renderer shows what the model wrote in a step before without its thinking, and without the blank lines around it: as the parser read it. The context no longer depends on how the model's template opened its turn, or on whether the model thought. The renderers move up a version: `append_only@3`, `ledger@2`, `evolving_report@1`, `belief_freeform@1`. Given `past=PastOutput.AS_WRITTEN`, a renderer shows the output as it was written, under its former version.

### Names a log records

| Name | What it names |
| --- | --- |
| `ledger@2`, `append_only@3`, `evolving_report@1`, `belief_freeform@1` | The renderers that show past outputs without their thinking. With `PastOutput.AS_WRITTEN`, the former versions `ledger@1`, `append_only@2`, `evolving_report@0`, `belief_freeform@0` |
| `{search tool}+title{weight}` | The search over a fixed corpus whose documents have titles, with the weight of a title |
| `quote_not_found_again` | The reason a quote not found again for the same claim is rejected for, when the harness tells repeats so |
| `quote_repeats` | The setting of the harness that does so, in the settings of the task |

## 0.2.1 (2026-12-02)

### Fixed

- Saving a task under a name that a running task holds wrote a broken generation at the next sync of the running task: its segments overlapped, and the task could not be opened again. `save_task` now holds the task for its one writer, as `RunningTask` does, and stops when another writer holds it. `RunningTask.sync` stops, changing nothing, when another writer wrote a generation since the task was opened or last synced.
- A running task whose process stopped before its first step began could be neither resumed nor opened again under its name. `RunningTask.discard_opening` empties what such an opening recorded, so that the task can be opened again; it refuses a task that began its first step or whose opening was synced.
- With repeated searches turned down, a search whose process stopped before it returned was turned down when it was made again after going on, so the task never got its documents. A search now counts as made once it has returned.

## 0.2.0 (2026-12-02)

### What it holds

- The contract, still a draft at version 0: a `MODEL_CALLED` op may state the `purpose` of the call, written as lowercase names joined by dots (`advice.stop`), and has a fourth role, `helper`, for a call that decides nothing in the state. A call of a helper must state its purpose. Logs that 0.1.0 wrote remain valid. The conformance data holds the new vocabulary, and its story a call of a helper.
- The contract: the op `RUN_RESUMED`, written by the kernel with no fields. It says that the process that wrote the entries before it stopped there and another went on, and that the step it was in ended, at whatever point it stopped. It changes nothing in the state but its position. The conformance story holds one.
- The contract: the head of a log (`LOG_ORIGIN`, `extend_head`, `log_head`). One digest stands for every entry of a log up to a position, in their order: the head of the empty log is the digest of `limonium-log@0` and a line feed, and every entry moves it on to the digest of the head before and the entry's line. Two logs with the same head at a position hold the same entries up to it, and a head is carried on from any position with the later entries alone. Heads are derived and no entry records one; the op vocabulary and the state are unchanged. The conformance data holds the head after every entry of its log.
- `limonium.local`: a task is written to a directory and read back. Blobs are kept once under a root that several tasks share; each task has segments of its log and a manifest for each generation, in a format that its manifests name. Reading back checks every segment and blob against the manifest, and the log against the state it names. An earlier generation can be read back too, as the task was when that generation was written.
- Tasks on disk are written in the format `limonium-task@2`, which follows `limonium-task@1` of earlier development versions: a manifest names the head of its log (`log_head`) in place of the digest of its bytes, and the head after every segment, so a reader can say which segment does not continue the log before it. Tasks written as `limonium-task@1` are still read and checked as before; continuing one writes the next generation in the new format. `Manifest.from_bytes` became `read_manifest`.
- `FileLog` in `limonium.local`: the log of a running task kept in one file, which goes into `Ports.log` in place of `MemoryLog`. Every entry is written as its line and synced before `append` returns (with `F_FULLFSYNC` where the platform has it), so the file holds the same bytes as a segment of a saved task. One writer keeps the file at a time. Opening the file reads the entries back and removes a last line that was cut off before its end; a whole line that does not read as the next entry of the log stops the opening. A branch is kept in the file that a given function names, or in memory. POSIX systems only.
- `RunningTask` in `limonium.local`: a task kept on disk while it runs, held by one writer. Its log joins the segments synced so far with an open log, `open.jsonl`, which holds the entries since and is on disk as each is recorded; `ports()` gives it to `Episode.open` or `Episode.resume`. `sync()` renames the open log to the next segment, without copying a line, and writes the next generation. Opening finishes a sync that stopped after the rename; files that do not show such a sync stop the opening, and nothing is written then. Blobs are kept under the root, as `save_task` keeps them. A branch is kept in memory. `FileLog` takes the position of the first entry its file holds (`first`).
- `Episode.resume`: a task goes on after the process that wrote its log stopped, from the entries its log holds. It records `RUN_RESUMED`, finishes recording a fetched source it stopped in (the invalidations and the extracted text that should follow it), and ends the step it stopped in at whatever point it stopped: the rest of what the policy proposed is not carried out, and the task is sealed if it holds an answer or has reached its last step. A task that had not begun its first step is not resumed; open it again. A replay of such a task stops where the task stopped and goes on the same way, and calls of helpers that the driver recorded are replayed in the order of the log.
- `limonium.llama`: a policy for a model behind a server compatible with llama.cpp's `llama-server`, with the standard library only. It has the server apply its chat template, puts the opening the template writes of the model's turn back in front of the output, takes the tokens read from the cache as those evaluated less those computed anew, and records fractional settings in thousandths.
- `ServerPolicy` takes strings at which the server ends the output (`stop`). A small model that goes on to write the results of its own search can be stopped where it begins to. The strings are recorded with the settings of the call, and only when there are any.
- `carry_out` in `limonium.episode`: a policy is given the context of each step until the episode ends.
- Advisers: a harness can name a stop adviser and a search adviser (`Advisers`). They are asked about every answer the policy gives and every search it issues; what they say is recorded as a call of a helper for the purpose `advice.stop` or `advice.search`, and changes nothing else. `advice_given` in `limonium.calls` reads it back, and a replay gives it again. `purpose_of` returns the purpose a recorded call states. A harness with advisers names them in the settings of its task; one without records the same settings as before.
- `Episode.record_helper`: whoever drives an episode records the calls it makes of other models beside the policy, such as a scorer of candidate searches, each as a call of a helper for a purpose of its own (`score.queries`). A call can be recorded while the task is open: before a context is asked for, while it is shown, or after a step. It is billed with the helpers, a replay records it again where it stood, and it changes nothing in the state. The purposes of the harness itself (`advice.stop`, `advice.search`, `notes.state`) cannot be used. `helper_calls` in `limonium.calls` reads every call of a helper back, with the name of who was called; `advice_given` returns the advice among them as before.
- The settings of every model call are stored as a blob under the digest the log already records, so they can be read back. A replay gives the policy the settings it recorded.
- Accounting: `Usage.helpers` holds the calls of models other than the policy, and `Usage.total_cost` adds them to the policy's. `Usage.calls` and `Usage.cost` are the policy's as before. A helper is billed against its own earlier calls for the same purpose with the same model.
- A harness can turn down a search the task has issued before (`Repeats.TURNED_DOWN`): the search is not carried out again and is recorded as rejected for the reason `already_searched`, which the next context shows with the query. By default a repeated search is carried out as before. A harness that turns repeats down says so in the settings of its task.
- Guides: a renderer can open a context with another guide given as text (`TextGuide`), or with none (`NO_GUIDE`), instead of the standard one. Such a renderer adds `+guide:` and the guide's name to its own name; with the standard guide, the names stay as they were.
- The renderer `ledger@1`, and every renderer that cuts documents down, finds the words to look for in Japanese too. A search or a question written without spaces used to count as one word, which no document holds, so only the beginning of each document was shown. A stretch with kana or kanji now gives its runs of kanji, of katakana, and of letters and digits, of two characters or more. Contexts in languages written with spaces are byte for byte what `ledger@0` gave; the name changes because contexts in Japanese do.
- The renderer `append_only@2` cuts down the documents of the last step when that step alone exceeds the budget, around the words the step searched for, as the ledger does. Before, the last step was always shown whole, so a search that returned long documents gave a context far beyond the budget. A context that fits is as it was.
- The renderer `append_only@1` named the parts of the question at the head of every context, and `append_only@2` does so too. `append_only@0` did not, so a model it carried could not tell what an answer was held back for.
- The renderer `evolving_report@0`: the model rewrites a report of what it found in every step, and each context holds the guide with a request for the report (`REPORT_GUIDE`), the question with its parts, the latest report, the numbers of the claims that can be cited and the last step. The parser does not read `<report>`, so a report proposes nothing.
- The renderer `belief_freeform@0` and the writer of notes (`StateWriter`, `Harness.state_writer`): after every step that does not end the task, the writer is given the task and writes notes on it, which the renderer shows with the question, its parts, the numbers of the claims that can be cited and the last step. The writer's calls are recorded as calls of a helper for the purpose `notes.state`, billed among `Usage.helpers`, and given again by a replay. A harness with a writer names it in the settings of its task.
- Both of these renderers name the claims that can be cited in one line, by their numbers only (`Claims that can be cited now: c1 c3`). Which claims can be cited changes as a task goes on and only the task knows; what each claim says is left to the report or the notes.
- `limonium.corpus`: a fixed corpus as a search tool, ranked by BM25 in SQLite's FTS5 with ties broken by URL, by words or by trigrams, and as a fetch tool by URL. No part of a query is read as syntax of the index. The tool's name records the corpus, the version of SQLite, the tokenizer and the number of documents returned.
- `outside_thinking` in `limonium.parse` returns an output without the thinking that the parser sets aside.
- `Completion` is defined in `limonium.ports`, next to `Advice` and the advisers; it is still exported where it was.

### Names a log records

| Name | What it names |
| --- | --- |
| Contract version `0` | Still a draft. It adds the `purpose` of a model call and the role `helper`, the op `RUN_RESUMED`, and the head of a log, whose chain starts from `limonium-log@0` |
| `tags@2` | The format in which a model's output is read, as in 0.1.0 |
| `ledger@1`, `append_only@2`, `evolving_report@0`, `belief_freeform@0` | The renderers. A renderer that does not show the standard guide adds `+guide:` and the guide's name |
| `limonium-task@2` | The format of a task on disk. `limonium-task@1`, written by development versions before it, is still read |
| `advice.stop`, `advice.search`, `notes.state` | The purposes the harness records the calls of its own helpers for. A driver records its calls under purposes of its own |
| `already_searched` | The reason a search the task issued before is turned down |
| `{name}+fts5@{version of SQLite}+{words or trigrams}+k{k}`, `{name}+fetch@1` | The search and fetch tools over a fixed corpus |

### Known limits

- What is kept on disk was tested against processes that were killed, not against a loss of power. Where the platform has `F_FULLFSYNC`, as macOS does, it is used in place of `fsync`; the tests pass on macOS, but how long a full sync takes there was not measured.
- There are no checkpoints. At the sizes measured so far, folding a log took about a fourteenth of the time it took to read it, and the document of a state does not keep the order of every table, which some derivations depend on.
- A task whose process stopped before its first step began is not resumed, since its log cannot tell whether its opening was whole: open it again.
- A branch of a running task is kept in memory, and a sealed task keeps an empty open log after its last sync.
- Segments are not compressed.

## 0.1.0 (2026-12-01)

The first version: a harness for reinforcement-learning experiments. A task runs in memory in one process, can be branched at any point, and leaves a log from which its rewards and costs are computed.

### What it holds

- The contract, version 0: the encoding of ops, the identifiers, the invariants of a log, the rules that derive the standing of claims and questions, and the anchoring of quotes, with [conformance data](https://github.com/tkhshtsh0917/limonium/tree/v0.1.0/conformance/v0) for implementations in other languages.
- The kernel, the single writer of a task's log, with in-memory stores and forks.
- Episodes, which carry a task forward step by step without calling a model themselves, and the rules for when an answer ends a task.
- Two renderers: a plain baseline, and a ledger whose choices can each be switched for a plain alternative.
- Accounting, rewards, trajectories and replay, all computed from the log.

The [README of 0.1.0](https://github.com/tkhshtsh0917/limonium/blob/v0.1.0/README.md#what-is-implemented) describes each of these.

### Names a log records

| Name | What it names |
| --- | --- |
| Contract version `0` | How ops are encoded and how state is derived from them. A draft: it may change before it is frozen, and a later version need not read a log written under the draft |
| `tags@2` | The format in which a model's output is read |
| `append_only@0`, `ledger@0` | The renderers, with the guide they show a model |

From this version on, a change to what the parser reads or to what a renderer writes gets a new name, so that a log tells what it was written with.

### Known limits

- Nothing is persisted. Local persistence, checkpoints and recovery are planned for 0.2.0.
- There is no judge. A claim can be cited on a quote that was anchored in a stored text (`required_tier=0`); the contract has verdicts of judges, but nothing in this version gives one.
- With a model as the policy, the harness was measured on a small scale only: one model (Qwen3.5-4B, quantized to 4 bits, served by llama.cpp), three questions over six documents. The guide was revised once on what these runs showed, so it has been tried against this model alone. What the runs showed:
  - A question that needs two hops was rarely answered, and a question the documents do not answer drew a wrong answer in about a third of the runs. Both were measured with the guide as it stood one small revision before this version.
  - With thinking switched on, about four in ten outputs were cut off at the limit of 2,048 tokens or never closed their thinking. Nothing is read from thinking, closed or not, so an output that ends inside its thinking proposes nothing. The guide of this version was measured with thinking switched off only.
  - A model cites names it gave to claims in an earlier output, although a name holds for one output.
- `usage` charges a model call by what its context shares with the context before it. The llama.cpp server, given contexts wrapped in a chat template, reused about 500 tokens fewer per call than that. `reported_usage` bills by what the server reported; where costs are compared, report both.
- The number of output tokens counted from the recorded text can differ from the number the server reports. Where the cause was found, the model had spelled out `<think>` or `</think>` in ordinary tokens.

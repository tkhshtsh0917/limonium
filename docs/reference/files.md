# Files a task is kept in

A store of objects — a local root, a bucket below a prefix, or memory — keeps tasks under these keys:

| Key | What it holds |
| --- | --- |
| `blobs/{aa}/{bb}/{sha256}` | a blob, named by the digest of its bytes |
| `tasks/{name}/log/{first:020}-{last:020}.{sha256[:16]}.jsonl` | a segment: the entries `first` to `last` |
| `tasks/{name}/manifest/{generation:020}.json` | a generation of the task |
| `tags/{tag}.json` | a tag |

`{aa}` and `{bb}` are the first two pairs of characters of the digest. A name of a task or a tag is 1 to 200 letters, digits, dots, underscores or hyphens, not starting with a dot. A key is one or more parts of those characters, none starting with a dot, joined by `/`: at most 1,024 characters in all, with no limit on a part (`object_key`).

Blobs and segments are written with `put` under keys that name their content, so writing one again writes the same bytes. A manifest and a tag are written with `put_new`, only if the key is new: of writers that race for one, exactly one succeeds, and what it wrote stays.

On a local root, a running task also keeps three files beside its task: `writer.lock`, which keeps a second local writer out and holds, a line for each, the epochs the running task opened at (a lock with none, as 0.3.0 left it, is not checked); `open.jsonl`, the entries since its last segment; and, while it syncs, `sync.json`, which names the segment its open log becomes. None of them belongs to the task, but a `DirectoryObjectStore` of the root lists them with the rest: leave them out when copying a root to a bucket. A bucket opened with the check holds `limonium/probe`, an empty object below the store's prefix.

A segment that no manifest names is left where it is, unread: a writer that stopped, or was stopped, before its manifest leaves one. Opening a running task finishes only the sync that `sync.json` names: it writes the next generation if none was written since, and copies the segment back to the open log if another writer wrote one with the same entries, as `take_over` does; the segment itself stays, unread unless a manifest names it. A sync that loses to another writer leaves its open log as it was, unless that writer wrote the same segment: then the entries are in that writer's generation. A task last written in `limonium-task@2` or before was synced without that file; there, the one segment no manifest names is taken as the open log of a sync that stopped, as 0.2.x did.

## Segments

A segment holds the entries `first` to `last`, one line for each entry in its canonical byte form, each line ending in a line feed. The part of its key after the range is the start of the SHA-256 digest of its bytes, so two writers who write the same entries differently never write under one key. Segments written before 0.3.0 are named without it, and are still read.

## Manifests

A manifest is canonical JSON. In the format `limonium-task@3`:

| Field | What it holds |
| --- | --- |
| `format`, `contract` | `limonium-task@3` and the contract version |
| `task`, `generation` | the identifier of the task (forks of a task share it) and the generation, from 1 |
| `segments` | every segment in order: `first`, `last`, `key` (below the task's prefix), `size`, `sha256`, and `head`, the head of the log after its last entry |
| `entries`, `log_head` | how many entries the generation holds, and the head of the log after the last |
| `state_hash`, `sealed` | the hash of the state the entries fold into, and whether the task is sealed |
| `blobs` | every blob the entries refer to |
| `epoch` | the epoch of the writer that holds the task: 0 for a new task, one higher after each `take_over` |

Earlier formats are still read. `limonium-task@2` names no epoch; it is held at epoch 0, and continuing it writes `@3`. `limonium-task@1` names no heads, but `log_sha256`, the digest of the segments joined in order.

Reading a task checks every segment against its size and digest, that the segments continue each other at the heads they name, that the entries fold into the state the manifest names, and every blob against its digest.

## Tags

A tag is canonical JSON in the format `limonium-tag@1`: `tag`, `task`, `generation`, and `manifest_sha256`, the digest of the bytes of that generation's manifest. Reading a tag checks that the manifest is still the one that was tagged.

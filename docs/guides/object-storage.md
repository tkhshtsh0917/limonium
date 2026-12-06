# Keep tasks in object storage

A task can be kept in any store of objects: byte strings under keys (`ObjectStore`). A local directory is one (`DirectoryObjectStore`), memory is another (`MemoryObjectStore`), and an S3-compatible bucket is a third (`S3ObjectStore`). All of them keep a task under the same keys and in the same bytes, so a task written to one can be copied to another as it is and read there.

This came with 0.3.0.

## Write, read, hand over, tag

Continuing the [Quickstart](../getting-started/quickstart.md), with a store in memory standing in for a bucket:

```python
from limonium import MemoryObjectStore
from limonium.local import (
    TaskTakenOver,
    load_tagged,
    load_task_from,
    save_task_to,
    tag_task,
    take_over,
)

bucket = MemoryObjectStore()
entries = episode.kernel.entries()

# One machine saves the task half way, at epoch 0, and names that point.
save_task_to(bucket, "velmora", entries[:6], ports.blobs, epoch=0)
tag_task(bucket, "halfway", "velmora")

# Another machine takes the task over and saves the rest.
epoch = take_over(bucket, "velmora")
save_task_to(bucket, "velmora", entries, ports.blobs, epoch=epoch)

# The first machine is stopped before it writes anything.
try:
    save_task_to(bucket, "velmora", entries, ports.blobs, epoch=0)
except TaskTakenOver as stopped:
    print(stopped)

print(
    load_task_from(bucket, "velmora").manifest.generation,
    len(load_tagged(bucket, "halfway").entries),
)
print(sorted({key.split("/")[0] for key in bucket.keys()}))
```

```text
'velmora' was taken over at epoch 1; this writer holds epoch 0
3 6
['blobs', 'tags', 'tasks']
```

- `save_task_to(store, name, entries, blobs)` writes the blobs the entries need, a segment with the entries that are new, and last a manifest of the next generation, written only if no other writer wrote that generation. Nothing that was written is changed.
- `load_task_from(store, name, generation=None)` reads a task back and checks every part of it, as `load_task` does on disk. `task_names_in(store)` lists the tasks a store keeps.
- `take_over(store, name)` reads the task back, checks it, and writes its next generation with the same log at the next epoch. A writer that gives its `epoch` to `save_task_to` is stopped with `TaskTakenOver` once a writer of a later epoch holds the task: before it writes anything, or at its commit when the task was taken over while it wrote. `save_task_to` without an `epoch` and `save_task` write at the epoch the task is held at, and are not stopped. A `RunningTask` that was taken over fails its next sync, and opening it again stops while its open log holds entries of the earlier epoch. `take_over` does not wait for the lock of a running task. Take a task over when the writer it is taken from is gone, and give every writer that may be taken over its epoch.
- `tag_task(store, tag, name, generation=None)` names one generation of a task. A tag is written once: the same name always names the same point, and another point needs another name. `load_tagged(store, tag)` reads that generation back, and refuses it if its manifest is no longer the one that was tagged.

## An S3-compatible bucket

`limonium.s3` needs the `s3` extra (`boto3`). `S3ObjectStore` takes a boto3 client: where to connect, how to sign in and how to retry are the client's settings.

```python
import boto3
from botocore.config import Config

from limonium.s3 import S3ObjectStore

client = boto3.client(
    "s3",
    endpoint_url="https://storage.example.com",
    config=Config(
        request_checksum_calculation="when_required",
        response_checksum_validation="when_required",
    ),
)
store = S3ObjectStore(client, "my-bucket", prefix="runs/")
save_task_to(store, "velmora", entries, ports.blobs, epoch=0)
```

Writing a key only if it is new is the one step the storage must make atomic, and it is what keeps two writers from both committing the same generation. Amazon S3 and the stores that follow it take `If-None-Match: *`; Google Cloud Storage takes `x-goog-if-generation-match: 0` instead (`dialect=Dialect.GCS`; the header goes on the store's conditional writes alone, so the client may be shared). Opening a store writes the key `limonium/probe` twice with that condition, and refuses a store that lets the second write through (`UnsupportedStore`). A reader without leave to write opens with `check=False`.

boto3 from 1.36 sends checksums with every upload, which some S3-compatible stores refuse; the two settings in the `Config` above turn that off where the store needs it. A conditional write that meets another one under way (HTTP 409) is sent again: at most three times in all.

If the answer to a conditional write is lost and botocore sends it again, the store refuses it, as the key is there: the write made it. `put_new` then says that it was not written. Saving again is safe, as it finds the generation that was written; `take_over` and `tag_task` may fail though they wrote, which reading the task or the tag shows.

Listing costs requests as a store grows: saving lists the manifests of its task, and `task_names_in` lists every key below `tasks/`. On a local root, a file system that does not tell upper case from lower case (the default on macOS) keeps `Acme` and `acme` as one task, and `put_new` needs hard links, which some file systems (exFAT, some network mounts) do not offer.

## Counting requests and bytes

An object storage charges by requests and by the bytes it sends out. `StoreCounts` in `limonium.accounting` counts them as they happen: `S3ObjectStore(..., counts=counts)` adds the requests it sends by the names of their S3 operations: every write, answered or not, each write sent again after a conflict included, and every read and page of a listing that was answered (the retries of botocore itself are not seen), and `CountedObjectStore(store)` counts the calls to any store, failed or not. `counts.as_dict()` reads them as plain values.

```python
from limonium.accounting import CountedObjectStore

counted = CountedObjectStore(MemoryObjectStore())
save_task_to(counted, "velmora", entries, ports.blobs)
print(dict(counted.counts.requests))
```

Saving the finished task listed the generations once, looked for each of its eight blobs before writing it, wrote the blobs and one segment, and committed one manifest:

```text
{'keys': 1, 'get': 8, 'put': 9, 'put_new': 1}
```

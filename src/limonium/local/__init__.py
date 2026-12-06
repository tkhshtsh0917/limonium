"""Tasks in a store of objects or on local disk, and the running log of a task kept in a file.

A task is written to a store of objects (`save_task_to`) and read back from it (`load_task_from`).
A local root is one such store (`DirectoryObjectStore`), written by `save_task` and read by
`load_task` under the same keys. Several tasks share one root or store. Blobs are kept once in it,
named by their digest, so tasks that fetched the same documents do not keep copies of them. Each
task is kept under a name its writer gives: branches of one task share its identifier, so the
identifier cannot tell them apart.

    blobs/{aa}/{bb}/{sha256}
    tasks/{name}/log/{first_seq:020}-{last_seq:020}.{sha256[:16]}.jsonl
    tasks/{name}/manifest/{generation:020}.json
    tags/{tag}.json

A log is written in segments, one line for every entry in its canonical byte form, each under a key
that names the start of its digest. A manifest says which segments and blobs make up the task in one
generation, names the head of its log, and the epoch of the writer that holds it (`take_over` moves
it to the next). Writing a task again adds a segment with the entries that are new and a manifest of
the next generation; nothing that was written is changed. A tag names one generation of a task
(`tag_task`), is written once, and reads that generation back (`load_tagged`).
"""

from .blobs import DirectoryBlobStore, ObjectBlobStore
from .errors import StoredTaskError, TaskTakenOver
from .handover import take_over
from .loading import SavedTask, load_task, load_task_from, task_names, task_names_in
from .manifest import FORMAT, FORMAT_WITHOUT_EPOCH, FORMER_FORMAT, Manifest, Segment
from .objects import DirectoryObjectStore
from .reading import read_manifest
from .running import FileLog
from .saving import save_task, save_task_to
from .tags import TAG_FORMAT, load_tagged, tag_names, tag_task, tagged
from .task import RunningTask

__all__ = [
    "FORMAT",
    "FORMAT_WITHOUT_EPOCH",
    "FORMER_FORMAT",
    "TAG_FORMAT",
    "DirectoryBlobStore",
    "DirectoryObjectStore",
    "FileLog",
    "Manifest",
    "ObjectBlobStore",
    "RunningTask",
    "SavedTask",
    "Segment",
    "StoredTaskError",
    "TaskTakenOver",
    "load_tagged",
    "load_task",
    "load_task_from",
    "read_manifest",
    "save_task",
    "save_task_to",
    "task_names",
    "tag_names",
    "tag_task",
    "tagged",
    "take_over",
    "task_names_in",
]

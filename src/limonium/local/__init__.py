"""Tasks on local disk: a task is written to a directory and read back from it, and a running log is kept in a file.

Several tasks share one root. Blobs are kept once under the root, named by their digest, so tasks
that fetched the same documents do not keep copies of them. Each task is kept under a name its
writer gives: branches of one task share its identifier, so the identifier cannot tell them apart.

    {root}/blobs/{aa}/{bb}/{sha256}
    {root}/tasks/{name}/log/{first_seq:020}-{last_seq:020}.jsonl
    {root}/tasks/{name}/manifest/{generation:020}.json

A log is written in segments, one line for every entry in its canonical byte form. A manifest says
which segments and blobs make up the task in one generation, names the head of its log, and the
epoch of the writer that wrote it. Writing
a task again adds a segment with the entries that are new and a manifest of the next generation;
nothing that was written is changed.
"""

from .blobs import DirectoryBlobStore
from .errors import StoredTaskError
from .loading import SavedTask, load_task, task_names
from .manifest import FORMAT, FORMAT_WITHOUT_EPOCH, FORMER_FORMAT, Manifest, Segment
from .objects import DirectoryObjectStore
from .reading import read_manifest
from .running import FileLog
from .saving import save_task
from .task import RunningTask

__all__ = [
    "FORMAT",
    "FORMAT_WITHOUT_EPOCH",
    "FORMER_FORMAT",
    "DirectoryBlobStore",
    "DirectoryObjectStore",
    "FileLog",
    "Manifest",
    "RunningTask",
    "SavedTask",
    "Segment",
    "StoredTaskError",
    "load_task",
    "read_manifest",
    "save_task",
    "task_names",
]

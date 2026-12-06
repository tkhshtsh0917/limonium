# Fixtures

Files kept as an earlier version wrote them, so that the tests read what that version wrote rather
than what the current code writes in an earlier format.

| Directory | What it holds |
| --- | --- |
| `written_by_0_2_2/ran` | The task `acme` of case 1, carried two steps by a running task of limonium 0.2.2 that synced after each: two generations in `limonium-task@2`, with segments named as 0.2.2 named them |
| `written_by_0_2_2/stopped` | The same task after one step, then a step more whose sync stopped after the open log was renamed |

`write_0_2_2.py` wrote them; its docstring says how to run it with the source of the tag `v0.2.2`.

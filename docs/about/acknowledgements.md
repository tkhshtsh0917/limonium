# Acknowledgements

limonium compares its own renderer with renderers that follow published designs:

- `evolving_report` follows the evolving report of IterResearch ([arXiv:2511.07327](https://arxiv.org/abs/2511.07327)): the model rewrites a report of what it found in every round, and its context holds the question, the report and the last step.
- `belief_freeform` follows the free-form belief state of CGDP/PBAI ([arXiv:2605.07042](https://arxiv.org/abs/2605.07042)): another model writes what the task has found out and what is still open after every step.

These renderers are reimplementations of the idea, not reproductions of the papers.

The search over a fixed corpus uses the full-text index FTS5 of [SQLite](https://www.sqlite.org/fts5.html), and the policy for local models talks to [llama.cpp](https://github.com/ggml-org/llama.cpp)'s server. Keeping tasks in a bucket uses [boto3](https://github.com/boto/boto3); its tests use [moto](https://github.com/getmoto/moto), and the racing writes were checked with [SeaweedFS](https://github.com/seaweedfs/seaweedfs).

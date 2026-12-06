# limonium development rules

- Read `CONTRIBUTING.md` for project settings, version ownership and verification commands.
- The encoding of ops, the identifiers and the rules that derive state are a contract. A change to it needs a decision about the contract version, matching documentation and regenerated conformance data (`mise run update-conformance`); review the difference. Tests compare with the conformance data and never write it.
- The kernel is pure functions over plain data; input and output, the clock and randomness come in through ports. The core uses the standard library only. `tokenizers` and `boto3` belong to their extras and must stay optional at import time; development and documentation tools belong to the `dev` and `docs` dependency groups.
- The kernel is the only writer of a log. Nothing about a reward or a cost is stored; both are computed from the log. A renderer is a function of the log: a change to what it shows needs a new version of its name.
- A change to the files a task is kept in needs a decision about the format name, matching documentation in `docs/reference/files.md`, and tests that old formats are still read.
- Keep package code, tests, documentation and development scripts separate. Explain responsibilities, inputs, outputs, failure conditions and constraints in docstrings; keep attribution and development history in documentation.
- Write public documentation in English. Public documentation must be sufficient without personal notes, private files or machine-specific paths. An example in the documentation that shows its output is run by the tests.
- Use `mise run setup` after an intentional dependency change; use `mise run check` for validation. Checks must not resolve or update dependencies, and must not download models or datasets.
- Add behaviour-based regression tests for fixes and examine related input boundaries. Do not suppress checks globally to hide failures.
- Keep source-only edits, commit creation, history rewriting, push, tags and publication as distinct authorizations. Preserve other contributors' work.
- Report actual commands and results. CI configuration is not evidence that hosted CI ran; tests against moto are not evidence about a real object storage.
- Use one argument per line in multiline calls, including documentation examples; keep simple short calls compact. Run the pinned Betterleaks scan as part of the shared checks.

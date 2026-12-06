# Contributing to limonium

## Project settings

| Setting | Source of truth |
| --- | --- |
| Purpose and deliverable | A Python library: a deterministic memory harness for information-seeking agents. See the [documentation](https://tkhshtsh0917.github.io/limonium/) |
| Target environments | One writer of a task at a time, in one process; tasks move between machines through a store of objects. Developed on macOS (arm64); CI runs on Linux and macOS |
| Python | Development version in `.python-version`; supported minimum in `pyproject.toml` |
| Tools | mise pins uv and Betterleaks in `mise.toml` |
| Dependencies | The kernel uses the standard library only. Counting tokens with a model's own tokenizer needs the optional extra `tokenizers`, and keeping tasks in an S3-compatible bucket the extra `s3`. Developer tools use the `dev` group and the documentation tools the `docs` group in `pyproject.toml` |
| Reproducibility | `uv.lock` pins the development and CI environment |
| Quality | Ruff formatting and lint, mypy, pytest, package build, a strict build of the documentation site, Betterleaks; the Git hooks run the same tools on each commit |
| Documentation | A short README for users; concepts, guides, reference and design notes in `docs/`, built with Zensical and published on GitHub Pages; the API reference comes from the docstrings. In English |
| Distribution | Source repository only. No package publishing job is configured |
| License | Apache-2.0; LICENSE and NOTICE are included in the wheel and the sdist |

The package version is defined by `project.version`; the exported `__version__` must agree.

## Setup and validation

Install [mise](https://mise.jdx.dev/getting-started.html), inspect the checkout configuration, then run:

```bash
mise trust
mise install
mise run setup
mise run check
```

`setup` installs the locked dependencies, the documentation tools and the Git hooks. `check` runs formatting, lint, mypy, the tests, the package build with a check that the sdist holds every test, the conformance data and the documentation whose examples the tests run, a strict build of the documentation site, and the secret scan with `uv run --frozen --no-sync`, so it never resolves or updates dependencies. For an intentional dependency change, edit `pyproject.toml`, run `mise exec -- uv lock`, review the diff, then run setup and check. `mise run format` applies formatting, and `mise run docs-serve` previews the documentation.

The main CI job runs the same setup and check tasks. The documentation is built again and published from main by a workflow of its own. A compatibility job runs the tests on the oldest supported Python and on a newer one. Actions are pinned to commit SHAs; update the SHA and the version comment together. Every change starts CI, Markdown included, since the tests run the examples of the README and of the documentation; a newer push to the same ref cancels the run in progress.

## The contract

The encoding of ops, the identifiers and the rules that derive state form a contract that does not depend on the implementation language. A change to it needs a decision about the contract version, matching documentation and updated conformance tests.

The [conformance data](https://github.com/tkhshtsh0917/limonium/tree/main/conformance/v0) pins the contract down for implementations in any language. The tests compare with it and never write it. After a deliberate change of the contract, run `mise run update-conformance` and review the difference; `anchoring.json` is written by hand.

The kernel is written as pure functions over plain data. Input and output, the clock and randomness are passed in through ports. Values that cross the boundary of the kernel must be expressible as canonical JSON.

## Code

- Names state intent. Use one word per concept.
- A function does one thing at one level of abstraction. Keep arguments few; do not switch behaviour with a boolean argument. Separate functions that change state from functions that return a value.
- Report failure with an exception that says what failed and for which input. Do not return `None` to signal failure.
- Explain responsibilities, inputs, outputs, failure conditions and constraints in docstrings. Use comments for reasons, not for restating the code.
- Add type hints everywhere. Put meaningful blank lines between input validation, computation and state changes. In multiline calls, put one argument per line with a trailing comma; keep simple short calls compact.
- Keep a module to about a hundred lines and a function to about thirty. Split by what each part is responsible for, not by the count: a table, the list of what a package exports and test data may run longer, and so may a class whose methods belong together.
- A leading underscore means private to the module. What the modules of a package share has no underscore and a docstring; the `__init__` of the package says what is public.
- Do not suppress a check globally to hide a failure.

## Tests

- Fixes need a test that fails before the fix, preferably against an independent oracle such as a hand-built log with a known answer.
- Test behaviour and the contract, not a copy of the implementation. Cover the relevant boundaries.
- Tests are fast, independent and repeatable. No check downloads a model or a dataset.
- Tests follow the packages: a directory for each area, a module for each topic, and what the tests of an area share in a module next to them. Module names are unique across the directories.

## Commits

- One meaningful change per commit, with the code, tests and documentation it needs.
- Subjects start with a type prefix such as `feat:`, `fix:`, `docs:`, `test:` or `chore:`, followed by a lowercase summary in English. Add a scope where it helps, as in `feat(contract):`.

## Public content and secret scanning

Public documents are written in English. Public files must be sufficient without local notes and must not contain personal paths, private links, tokens or keys.

`mise run secrets` runs the pinned Betterleaks over the tracked files and all locally available Git refs. Provider validation is disabled; findings and scanner errors fail the task. Redacted reports stay in the ignored `build/security/`. Pattern detection does not guarantee that no secret exists.

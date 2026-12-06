# Install

limonium is installed from its repository; it is not published to a package index. It needs Python 3.11 or later and nothing else.

```bash
pip install "limonium @ git+https://github.com/tkhshtsh0917/limonium.git@v0.2.2"
```

This installs the latest version, 0.2.2. Without `@v0.2.2` you get the main branch, which can hold more than the latest version: the [changelog](../about/changelog.md) says what came with which version.

## Extras

| Extra | Adds | Needs |
| --- | --- | --- |
| `tokenizers` | counting tokens with a model's own tokenizer file (`limonium.counters.TokenizerCount`) | `tokenizers` |
| `s3` | keeping tasks in an S3-compatible bucket (`limonium.s3`), from the main branch | `boto3` |

Write `limonium[tokenizers]` or `limonium[s3]` in place of `limonium`. Without an extra, nothing imports what it needs: `import limonium` uses the standard library only.

## From a checkout

For development, see [Contributing](../about/contributing.md): mise pins the tools, and `mise run setup` installs the locked environment.

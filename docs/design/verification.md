# What is verified

What the checks of this repository show, and what they do not.

## Checked on every change

- The tests run on Linux and on macOS (arm64) in CI, and on the oldest supported Python and a newer one. They use no network, no model and no dataset.
- The contract is compared with the [conformance data](../concepts/contract.md#conformance-data): every valid log folds into the states it names, every rejected log is rejected for the invariant it names, and every anchoring vector gives its result.
- Replay: recorded tasks are carried out again from their logs and must render the same contexts and arrive at the same state, also after a process stopped and another went on.
- Rewards: the rewards of a prefix of a log are the first rewards of the whole log; a weight of zero turns its term off.
- Tasks kept on disk and in stores of objects: written, read back, continued, damaged on purpose and refused, stopped half way and finished, taken over by a writer of the next epoch with the earlier writer stopped, and tagged. A store in memory and a local root keep the same keys and the same bytes. Tasks that 0.2.2 wrote, kept in `tests/fixtures` as it wrote them, are read, continued and taken over.
- The S3-compatible store runs the same tests against moto, a mock of S3 in the same process.

## Checked by hand

- Racing writes of one new key on a real S3-compatible server (SeaweedFS 4.56, one machine, 16 writers for each of 200 keys): every key had exactly one winner, and it held what the winner wrote. A task was written, tagged, taken over and read back through the same server. `scripts/check_put_new.py` runs the race against any S3-compatible server (below).
- The policy for `llama-server` has carried out tasks with quantized models on GPUs; the logs it wrote replay.

To run the race again, start a server and point the script at it; with SeaweedFS:

```bash
weed server -dir=/tmp/seaweed -s3 -s3.port=8333 -ip=127.0.0.1 &
AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local \
  uv run python scripts/check_put_new.py http://127.0.0.1:8333 limonium-check
```

SeaweedFS takes several seconds for each key, as a conditional write takes a lock of its filer, and its first writes wait until that lock is up: `--seconds` and `--record` check the keys in parts.

## Not checked

- Amazon S3, Cloudflare R2 and Google Cloud Storage themselves, and the dialect of Google Cloud Storage. moto does not promise that racing conditional writes are atomic.
- Racing writers on several machines at once.
- How fast listing is in a store with many keys.
- Any claim about how well an agent researches with one renderer or another: that is for measurements, which are not part of this repository.

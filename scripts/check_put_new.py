"""Check against an S3-compatible server that writers racing for one new key leave exactly one winner.

    uv run python scripts/check_put_new.py ENDPOINT BUCKET [--keys 200] [--writers 16]
        [--first 0] [--seconds 0] [--record FILE] [--dialect s3|gcs]

The bucket is created if it is missing, and the keys are written below the prefix ``check/``. The
credentials are boto3's own (``AWS_ACCESS_KEY_ID`` and the others from the environment). For every
key, as many stores as there are writers, each over a client of its own, write it at once with
``put_new``; the check passes when exactly one was told its write went through and the key holds
what that one wrote. It prints ``PASSES`` and exits 0, or the keys that failed and exits 1.

A server that takes seconds for each key is checked in parts: ``--first`` names the first key of a
part, ``--seconds`` stops starting keys after that long, and ``--record`` adds a line for every key
checked to a file, from which the next part goes on.
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from typing import Any

import boto3
from botocore.config import Config

from limonium.s3 import Dialect, S3ObjectStore

PREFIX = "check/"


def client(endpoint: str) -> Any:
    """Return a client of the server at ``endpoint`` that sends each request once."""
    settings = Config(max_pool_connections=64, retries={"max_attempts": 1}, s3={"addressing_style": "path"})

    return boto3.client("s3", endpoint_url=endpoint, region_name="us-east-1", config=settings)


def race(stores: list[S3ObjectStore], key: str) -> str | None:
    """Let every store write ``key`` at once on the condition that it be new, and return what went wrong."""
    start, winners = threading.Barrier(len(stores)), list[int]()

    def write(number: int) -> None:
        start.wait()

        if stores[number].put_new(key, str(number).encode()):
            winners.append(number)

    threads = [threading.Thread(target=write, args=(number,)) for number in range(len(stores))]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    if len(winners) != 1:
        return f"{key}: {len(winners)} winners {sorted(winners)}"

    held = stores[0].get(key)

    return None if held == str(winners[0]).encode() else f"{key}: holds {held!r}, not what writer {winners[0]} wrote"


def checked(stores: list[S3ObjectStore], args: argparse.Namespace) -> list[str]:
    """Race for the keys of this part, record each, and return what went wrong."""
    started, problems = time.monotonic(), list[str]()

    for number in range(args.first, args.keys):
        if args.seconds and time.monotonic() - started > args.seconds:
            break

        problem = race(stores, f"tasks/race/manifest/{number:020}.json")
        problems += [problem] if problem else []
        print(f"key {number} {problem or 'ok'}", file=args.record or sys.stdout, flush=True)

    return problems


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("endpoint", help="the URL of the server, such as http://127.0.0.1:8333")
    parser.add_argument("bucket")
    parser.add_argument("--keys", type=int, default=200, help="how many keys to race for in all")
    parser.add_argument("--writers", type=int, default=16, help="how many writers race for each key")
    parser.add_argument("--first", type=int, default=0, help="the first key of this part")
    parser.add_argument("--seconds", type=float, default=0, help="stop starting keys after this long (0: never)")
    parser.add_argument("--record", type=argparse.FileType("a", encoding="utf-8"), help="add a line per key here")
    parser.add_argument("--dialect", choices=[dialect.value for dialect in Dialect], default=Dialect.S3.value)
    args = parser.parse_args(argv)
    dialect = Dialect(args.dialect)

    first = client(args.endpoint)

    if args.bucket not in [bucket["Name"] for bucket in first.list_buckets().get("Buckets", [])]:
        first.create_bucket(Bucket=args.bucket)

    # Opening one store with the check refuses a server that ignores the condition.
    S3ObjectStore(first, args.bucket, PREFIX, dialect)
    stores = [
        S3ObjectStore(client(args.endpoint), args.bucket, PREFIX, dialect, check=False) for _ in range(args.writers)
    ]
    problems = checked(stores, args)

    print("\n".join(problems[:20]) if problems else f"PASSES: keys {args.first} on, {args.writers} writers each")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

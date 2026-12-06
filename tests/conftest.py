"""What the tests need beyond the core: the tests of S3 run only where boto3 and moto are installed."""

from __future__ import annotations

import importlib.util

# boto3 and moto come with the dev group, not with the core: without them, the modules that need them are left out.
S3_READY = all(importlib.util.find_spec(module) is not None for module in ("boto3", "moto"))

collect_ignore = (
    []
    if S3_READY
    else ["s3", "test_object_stores.py", "accounting/test_store_counts.py", "test_readme.py", "s3_setup.py"]
)


def pytest_report_header() -> str:
    """Say whether the tests of S3 run."""
    return "S3: boto3 and moto found" if S3_READY else "S3: boto3 or moto missing, its tests are left out"

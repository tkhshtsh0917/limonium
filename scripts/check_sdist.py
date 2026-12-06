"""Check that the source distribution holds what is needed to run the tests from it.

Every file under `src`, `tests`, `conformance` and `docs` (whose examples the tests run) that Git
tracks or would add must be in the sdist that the build has just written. A test that ships without
the modules or the data it reads cannot be run by whoever unpacks the archive.

    mise run build
"""

from __future__ import annotations

import subprocess
import tarfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ["src", "tests", "conformance", "docs"]


def tracked_files() -> set[str]:
    """Files under the shipped directories that Git tracks, plus new files it would add."""
    listing = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", *SHIPPED],
        cwd=ROOT,
        text=True,
    )

    return {name for name in listing.split("\0") if name and (ROOT / name).is_file()}


def sdist() -> Path:
    """The archive that the build writes for the version in `pyproject.toml`."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    return ROOT / "dist" / f"{project['name']}-{project['version']}.tar.gz"


def packed_files(archive: Path) -> set[str]:
    """The files in ``archive``, named relative to the directory it unpacks to."""
    with tarfile.open(archive) as tar:
        names = [member.name for member in tar.getmembers() if member.isfile()]

    return {name.split("/", 1)[1] for name in names if "/" in name}


def main() -> None:
    """Fail when the archive is missing or lacks a tracked file."""
    archive = sdist()

    if not archive.is_file():
        raise SystemExit(f"{archive.name} not found in dist/. Build first.")

    tracked = tracked_files()
    missing = sorted(tracked - packed_files(archive))

    if missing:
        raise SystemExit(f"{archive.name} lacks {len(missing)} tracked files:\n" + "\n".join(missing))

    print(f"sdist: all {len(tracked)} files under {', '.join(SHIPPED)} are included.")


if __name__ == "__main__":
    main()

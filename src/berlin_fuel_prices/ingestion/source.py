"""Layout of the Tankerkönig data repository and access to it."""

import subprocess
from collections.abc import Iterable
from datetime import date
from pathlib import Path

DATASETS = ("prices", "stations")

# TODO: verify against the real files
REQUIRED_COLUMNS = {
    "prices": {
        "date",
        "station_uuid",
        "diesel",
        "e5",
        "e10",
        "dieselchange",
        "e5change",
        "e10change",
    },
    "stations": {
        "uuid",
        "name",
        "brand",
        "street",
        "house_number",
        "post_code",
        "city",
        "latitude",
        "longitude",
    },
}


def csv_path(dataset: str, day: date) -> str:
    """Path of a daily file relative to the repository root."""
    return f"{dataset}/{day:%Y/%m}/{day:%Y-%m-%d}-{dataset}.csv"


def fetch_days(repo_url: str, target: Path, days: Iterable[date]) -> None:
    """Check out only the files of the given days, without history or other blobs."""
    if not (target / ".git").exists():
        target.mkdir(parents=True, exist_ok=True)
        _git(target, "init", "--quiet")
        _git(target, "remote", "add", "origin", repo_url)
    _git(target, "remote", "set-url", "origin", repo_url)
    _git(target, "fetch", "--quiet", "--depth=1", "--filter=blob:none", "origin", "HEAD")

    patterns = [f"/{csv_path(dataset, day)}" for day in days for dataset in DATASETS]
    _git(target, "sparse-checkout", "set", "--no-cone", "--stdin", stdin="\n".join(patterns))
    _git(target, "checkout", "--quiet", "--detach", "FETCH_HEAD")


def _git(cwd: Path, *args: str, stdin: str | None = None) -> None:
    subprocess.run(["git", *args], cwd=cwd, input=stdin, text=True, check=True)

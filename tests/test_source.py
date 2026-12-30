import subprocess
from datetime import date

import pytest

from berlin_fuel_prices.ingestion.source import csv_path, fetch_days

DAYS = [date(2026, 4, 1), date(2026, 4, 2), date(2026, 4, 3)]


def git(cwd, *args):
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, *args], cwd=cwd, check=True, capture_output=True)


def checked_out(path):
    return sorted(p.relative_to(path).as_posix() for p in path.rglob("*.csv"))


def expected(*days):
    return sorted(csv_path(dataset, day) for day in days for dataset in ("prices", "stations"))


@pytest.fixture
def remote(write_day, source_dir):
    for day in DAYS:
        # Identical files would share one blob.
        write_day(day, prices=f"prices {day}\n", stations=f"stations {day}\n")
    git(source_dir, "init")
    git(source_dir, "config", "uploadpack.allowFilter", "true")
    git(source_dir, "config", "uploadpack.allowAnySHA1InWant", "true")
    git(source_dir, "add", ".")
    git(source_dir, "commit", "-m", "data")
    return source_dir


def test_csv_path():
    assert csv_path("prices", DAYS[0]) == "prices/2026/04/2026-04-01-prices.csv"


def test_fetches_only_requested_days(remote, tmp_path):
    target = tmp_path / "clone"

    fetch_days(remote.as_uri(), target, DAYS[:1])

    assert checked_out(target) == expected(DAYS[0])
    missing = subprocess.run(
        ["git", "rev-list", "--objects", "--all", "--missing=print", "FETCH_HEAD"],
        cwd=target,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert missing.count("\n?") == 4


def test_second_fetch_picks_up_new_days(remote, tmp_path, write_day):
    target = tmp_path / "clone"
    fetch_days(remote.as_uri(), target, DAYS[:1])

    new_day = date(2026, 4, 4)
    write_day(new_day)
    git(remote, "add", ".")
    git(remote, "commit", "-m", "new day")
    fetch_days(remote.as_uri(), target, [DAYS[0], new_day])

    assert checked_out(target) == expected(DAYS[0], new_day)

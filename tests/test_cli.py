from datetime import date

import pytest

from berlin_fuel_prices.cli import REPO_URL_VAR, main


def run(source_dir, data_dir, start, end):
    dirs = ["--source-dir", str(source_dir), "--data-dir", str(data_dir)]
    return main(["ingest", "--start", start, "--end", end, *dirs])


def test_loads_every_day_of_the_range(write_day, source_dir, tmp_path):
    for day in (1, 2, 3):
        write_day(date(2026, 4, day))

    assert run(source_dir, tmp_path, "2026-04-01", "2026-04-03") == 0
    assert len(list((tmp_path / "raw" / "prices").iterdir())) == 3


def test_continues_after_a_missing_day(write_day, source_dir, tmp_path):
    for day in (1, 3):
        write_day(date(2026, 4, day))

    assert run(source_dir, tmp_path, "2026-04-01", "2026-04-03") == 1
    loaded = sorted(path.name for path in (tmp_path / "raw" / "prices").iterdir())
    assert loaded == ["day=2026-04-01", "day=2026-04-03"]


def test_rejects_reversed_range(source_dir, tmp_path):
    with pytest.raises(SystemExit):
        run(source_dir, tmp_path, "2026-04-03", "2026-04-01")


def test_requires_a_source(monkeypatch):
    monkeypatch.delenv(REPO_URL_VAR, raising=False)
    with pytest.raises(SystemExit):
        main(["ingest"])

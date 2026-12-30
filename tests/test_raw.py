import logging
from datetime import date

import duckdb
import pytest
from conftest import PRICES, STATIONS

from berlin_fuel_prices.ingestion.raw import IngestionError, ingest_day, partition_path

DAY = date(2026, 4, 1)


def read(path, columns="*"):
    return duckdb.sql(f"SELECT {columns} FROM read_parquet('{path.as_posix()}')").fetchall()


def test_keeps_only_the_region(write_day, source_dir, raw_dir):
    write_day(DAY)

    result = ingest_day(DAY, source_dir, raw_dir)

    assert (result.stations, result.prices) == (3, 4)
    stations = read(partition_path(raw_dir, "stations", DAY), "uuid")
    assert stations == [("berlin-1",), ("berlin-2",), ("potsdam-1",)]


def test_values_stay_unchanged_text(write_day, source_dir, raw_dir):
    write_day(DAY)
    ingest_day(DAY, source_dir, raw_dir)

    prices = read(partition_path(raw_dir, "prices", DAY), "date, e10")
    stations = read(partition_path(raw_dir, "stations", DAY), "name, street, brand")

    assert prices[0] == ("2026-04-01 08:30:00+02", "1.699")
    assert stations[0] == ("Tankstelle Mitte, Nord", "Teststraße", "ARAL")
    assert stations[1][2] is None


def test_partitions_are_readable_as_one_table(write_day, source_dir, raw_dir):
    for day in (DAY, date(2026, 4, 2)):
        write_day(day)
        ingest_day(day, source_dir, raw_dir)

    pattern = (raw_dir / "prices" / "*" / "*.parquet").as_posix()
    rows = duckdb.sql(
        f"SELECT day, count(*) FROM read_parquet('{pattern}', hive_partitioning = true) "
        "GROUP BY day ORDER BY day"
    ).fetchall()

    assert rows == [(DAY, 4), (date(2026, 4, 2), 4)]


def test_rerun_gives_the_same_result(write_day, source_dir, raw_dir):
    write_day(DAY)
    ingest_day(DAY, source_dir, raw_dir)
    first = {path: path.read_bytes() for path in raw_dir.rglob("*") if path.is_file()}

    ingest_day(DAY, source_dir, raw_dir)

    assert len(first) == 2
    assert {path: path.read_bytes() for path in raw_dir.rglob("*") if path.is_file()} == first


def test_rerun_replaces_changed_data(write_day, source_dir, raw_dir):
    write_day(DAY)
    ingest_day(DAY, source_dir, raw_dir)
    write_day(DAY, prices="\n".join(PRICES.splitlines()[:2]) + "\n")

    ingest_day(DAY, source_dir, raw_dir)

    assert len(read(partition_path(raw_dir, "prices", DAY))) == 1


def test_missing_file(source_dir, raw_dir):
    with pytest.raises(IngestionError, match="missing source file"):
        ingest_day(DAY, source_dir, raw_dir)


def test_missing_column(write_day, source_dir, raw_dir):
    write_day(DAY, prices=PRICES.replace("station_uuid", "station"))

    with pytest.raises(IngestionError, match=r"missing columns \['station_uuid'\]"):
        ingest_day(DAY, source_dir, raw_dir)


def test_failed_run_keeps_existing_partition(write_day, source_dir, raw_dir):
    write_day(DAY)
    ingest_day(DAY, source_dir, raw_dir)
    write_day(DAY, prices=PRICES.splitlines()[0] + "\n")

    with pytest.raises(IngestionError, match="no prices left"):
        ingest_day(DAY, source_dir, raw_dir)

    assert len(read(partition_path(raw_dir, "prices", DAY))) == 4


def test_warns_about_prices_without_station(write_day, source_dir, raw_dir, caplog):
    stations = "\n".join(line for line in STATIONS.splitlines() if "berlin-2" not in line)
    write_day(DAY, stations=stations + "\n")

    with caplog.at_level(logging.WARNING):
        result = ingest_day(DAY, source_dir, raw_dir)

    assert result.prices == 3
    assert "1 stations with prices but no master data" in caplog.text

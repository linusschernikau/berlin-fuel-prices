"""Load daily CSV files into the raw Parquet layer."""

import logging
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from berlin_fuel_prices.ingestion.source import REQUIRED_COLUMNS, csv_path

logger = logging.getLogger(__name__)

# Coarse on purpose: includes parts of Brandenburg, the exact filter lives in staging.
POST_CODE_PREFIXES = ("10", "11", "12", "13", "14")


class IngestionError(Exception):
    """A day could not be loaded."""


@dataclass(frozen=True)
class DayResult:
    day: date
    stations: int
    prices: int


def ingest_day(day: date, source_dir: Path, raw_dir: Path) -> DayResult:
    """Load one day, replacing any existing partition."""
    with duckdb.connect() as con:
        for dataset in ("stations", "prices"):
            _load_csv(con, dataset, source_dir / csv_path(dataset, day))

        con.execute(
            """
            CREATE TABLE stations AS
            SELECT * FROM stations_csv
            WHERE list_contains(?, left(trim(post_code), 2))
            ORDER BY uuid
            """,
            [list(POST_CODE_PREFIXES)],
        )
        con.execute(
            """
            CREATE TABLE prices AS
            SELECT * FROM prices_csv
            WHERE station_uuid IN (SELECT uuid FROM stations)
            ORDER BY station_uuid, date
            """
        )

        counts = {name: _scalar(con, f"SELECT count(*) FROM {name}") for name in REQUIRED_COLUMNS}
        for dataset, count in counts.items():
            if count == 0:
                raise IngestionError(f"{day}: no {dataset} left after the region filter")

        unknown = _scalar(
            con,
            """
            SELECT count(DISTINCT station_uuid) FROM prices_csv
            WHERE station_uuid NOT IN (SELECT uuid FROM stations_csv WHERE uuid IS NOT NULL)
            """,
        )
        if unknown:
            logger.warning("%s: %d stations with prices but no master data", day, unknown)

        for dataset in counts:
            _write_partition(con, dataset, partition_path(raw_dir, dataset, day))

    return DayResult(day, counts["stations"], counts["prices"])


def partition_path(raw_dir: Path, dataset: str, day: date) -> Path:
    # "day" instead of "date", which is already a column in the price files.
    return raw_dir / dataset / f"day={day:%Y-%m-%d}" / "data.parquet"


def _load_csv(con: duckdb.DuckDBPyConnection, dataset: str, path: Path) -> None:
    if not path.is_file():
        raise IngestionError(f"missing source file: {path}")
    try:
        # Everything stays text, types and time zones are handled in staging.
        con.execute(
            f"""
            CREATE TABLE {dataset}_csv AS
            SELECT * FROM read_csv(?, header = true, delim = ',', quote = '"', all_varchar = true)
            """,
            [str(path)],
        )
    except duckdb.Error as exc:
        raise IngestionError(f"cannot read {path}: {exc}") from exc

    columns = {row[0] for row in con.execute(f"DESCRIBE {dataset}_csv").fetchall()}
    if missing := REQUIRED_COLUMNS[dataset] - columns:
        raise IngestionError(f"{path}: missing columns {sorted(missing)}")


def _write_partition(con: duckdb.DuckDBPyConnection, table: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write next to the target and swap, so an aborted run leaves no partial file.
    tmp = path.with_suffix(".tmp")
    con.table(table).write_parquet(str(tmp), compression="zstd")
    os.replace(tmp, path)


def _scalar(con: duckdb.DuckDBPyConnection, query: str) -> int:
    return con.execute(query).fetchall()[0][0]

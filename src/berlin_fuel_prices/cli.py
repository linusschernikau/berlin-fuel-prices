import argparse
import logging
import os
import subprocess
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from berlin_fuel_prices.ingestion.raw import IngestionError, ingest_day
from berlin_fuel_prices.ingestion.source import fetch_days

# One day before the regulation starts, to know the prices at midnight on April 1.
FIRST_DAY = date(2026, 3, 31)
LAST_DAY = date(2026, 12, 31)

REPO_URL_VAR = "TANKERKOENIG_REPO_URL"

logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.start > args.end:
        parser.error("--start must not be after --end")

    days = [args.start + timedelta(days=i) for i in range((args.end - args.start).days + 1)]

    source_dir = args.source_dir
    if source_dir is None:
        repo_url = os.environ.get(REPO_URL_VAR)
        if not repo_url:
            parser.error(f"set {REPO_URL_VAR} or pass --source-dir")
        source_dir = args.data_dir / "source"
        try:
            fetch_days(repo_url, source_dir, days)
        except subprocess.CalledProcessError as exc:
            logger.error("download failed: git exited with code %d", exc.returncode)
            return 1

    failed = 0
    for day in days:
        try:
            result = ingest_day(day, source_dir, args.data_dir / "raw")
        except IngestionError as exc:
            failed += 1
            logger.error("%s", exc)
        else:
            logger.info("%s: %d stations, %d price rows", day, result.stations, result.prices)

    logger.info("%d of %d days loaded", len(days) - failed, len(days))
    return 1 if failed else 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="berlin-fuel-prices")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="load daily CSV files into the raw layer")
    ingest.add_argument("--start", type=date.fromisoformat, default=FIRST_DAY)
    ingest.add_argument("--end", type=date.fromisoformat, default=LAST_DAY)
    ingest.add_argument("--data-dir", type=Path, default=Path("data"))
    ingest.add_argument("--source-dir", type=Path, help="use local CSV files, skip the download")
    return parser

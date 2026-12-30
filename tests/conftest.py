from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from berlin_fuel_prices.ingestion.source import csv_path

STATIONS = """\
uuid,name,brand,street,house_number,post_code,city,latitude,longitude
berlin-1,"Tankstelle Mitte, Nord",ARAL,Teststraße,1,10115,Berlin,52.53,13.38
berlin-2,Tankstelle Wannsee,,Testweg,2a,14109,Berlin,52.42,13.17
potsdam-1,Tankstelle Potsdam,JET,Testallee,3,14467,Potsdam,52.40,13.06
hamburg-1,Tankstelle Hamburg,SHELL,Testplatz,4,20095,Hamburg,53.55,10.00
"""

PRICES = """\
date,station_uuid,diesel,e5,e10,dieselchange,e5change,e10change
2026-04-01 12:00:05+02,berlin-1,1.809,1.859,1.799,1,1,1
2026-04-01 08:30:00+02,berlin-1,1.709,1.759,1.699,1,1,1
2026-04-01 12:01:00+02,berlin-2,1.819,1.869,1.809,1,1,1
2026-04-01 12:00:30+02,potsdam-1,1.799,1.849,1.789,1,1,1
2026-04-01 12:00:10+02,hamburg-1,1.829,1.879,1.819,1,1,1
"""


@pytest.fixture
def source_dir(tmp_path: Path) -> Path:
    path = tmp_path / "source"
    path.mkdir()
    return path


@pytest.fixture
def raw_dir(tmp_path: Path) -> Path:
    return tmp_path / "raw"


@pytest.fixture
def write_day(source_dir: Path) -> Callable[..., None]:
    def write(day: date, prices: str = PRICES, stations: str = STATIONS) -> None:
        for dataset, content in {"prices": prices, "stations": stations}.items():
            path = source_dir / csv_path(dataset, day)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    return write

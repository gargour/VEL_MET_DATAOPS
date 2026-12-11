import json
from pathlib import Path

from jsonschema import Draft202012Validator


def test_contract_schemas_are_valid():
    for path in Path("contracts").glob("*.schema.json"):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))


def test_contracts_reject_negative_station_availability():
    schema = json.loads(Path("contracts/gbfs_station_status.schema.json").read_text())
    record = {"station_id": "s1", "observed_at": "2026-01-01T00:00:00Z", "ingestion_run_id": "r1", "num_bikes_available": -1}
    assert list(Draft202012Validator(schema).iter_errors(record))


def test_historical_weather_contract_accepts_reanalysis_rows():
    schema = json.loads(Path("contracts/historical_weather.schema.json").read_text())
    row = {"time": "2024-01-01T08:00", "temperature_2m": 2.5, "precipitation": 0.0,
           "weather_code": 1, "model": "era5"}
    assert not list(Draft202012Validator(schema).iter_errors(row))

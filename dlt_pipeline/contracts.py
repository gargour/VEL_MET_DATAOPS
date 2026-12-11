"""JSON Schema validation helpers for source contracts."""
import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    "station_status": ROOT / "contracts/gbfs_station_status.schema.json",
    "station_information": ROOT / "contracts/station_information.schema.json",
    "open_meteo": ROOT / "contracts/open_meteo.schema.json",
    "historical_trips": ROOT / "contracts/historical_trips.schema.json",
    "historical_weather": ROOT / "contracts/historical_weather.schema.json",
}


@lru_cache(maxsize=None)
def _record_validator(source: str):
    schema = json.loads(SCHEMAS[source].read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate_record(source: str, record: dict) -> None:
    errors = sorted(_record_validator(source).iter_errors(record), key=lambda e: list(e.path))
    if errors:
        detail = "; ".join(f"{'.'.join(map(str, err.path)) or '<record>'}: {err.message}" for err in errors)
        raise ValueError(detail)

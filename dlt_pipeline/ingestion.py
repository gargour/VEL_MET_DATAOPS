"""Current GBFS and Open-Meteo ingestion with retry-stable snapshot keys."""
from __future__ import annotations

import logging
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import dlt
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dlt_pipeline.contracts import validate_record
from dlt_pipeline.config import duckdb_path

LOG = logging.getLogger("vel_met.ingestion")
BASE = "https://gbfs.capitalbikeshare.com/gbfs/en"
METEO = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = (5, 30)
QUARANTINE_PATH = Path(os.getenv("QUARANTINE_PATH", "data/quarantine_records.jsonl"))
_QUARANTINE_BATCH: list[dict[str, Any]] = []


def _session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=3, connect=3, read=2, backoff_factor=0.5,
                  status_forcelist=(429, 500, 502, 503, 504), allowed_methods=("GET",))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({"User-Agent": "VEL_MET_DATAOPS/1.0"})
    return session


def _json(url: str, params: dict | None = None) -> dict[str, Any]:
    response = _session().get(url, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    try:
        payload = response.json()
    except requests.exceptions.JSONDecodeError as exc:
        raise ValueError(f"Non-JSON response from {url}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object from {url}")
    return payload


def _observation_context() -> tuple[str, str]:
    observed_at = os.getenv("OBSERVED_AT") or datetime.now(timezone.utc).isoformat()
    run_id = os.getenv("INGESTION_RUN_ID") or observed_at
    return observed_at, run_id


def _gbfs_rows(endpoint: str) -> Iterator[dict[str, Any]]:
    payload = _json(f"{BASE}/{endpoint}.json")
    data = payload.get("data")
    rows = data.get("stations") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ValueError(f"GBFS {endpoint} payload must contain data.stations list")
    observed_at, run_id = _observation_context()
    accepted = rejected = 0
    for ordinal, row in enumerate(rows):
        reason = None
        if not isinstance(row, dict) or not row.get("station_id"):
            reason = "missing station_id or record is not an object"
        elif endpoint == "station_status":
            for field in ("num_bikes_available", "num_docks_available"):
                if field in row and (not isinstance(row[field], int) or row[field] < 0):
                    reason = f"{field} must be a non-negative integer"
                    break
            for field in ("is_installed", "is_renting", "is_returning"):
                if field in row and row[field] not in (0, 1):
                    reason = f"{field} must be 0 or 1"
                    break
        elif endpoint == "station_information":
            for field, low, high in (("lat", -90, 90), ("lon", -180, 180)):
                value = row.get(field)
                if value is not None and (not isinstance(value, (int, float)) or not low <= value <= high):
                    reason = f"{field} must be a valid coordinate"
                    break
        if reason:
            rejected += 1
            quarantine = {"source_name": endpoint, "source_ordinal": ordinal,
                "raw_payload": row, "rejection_reason": reason,
                "rejected_at": observed_at, "pipeline_run_id": run_id}
            quarantine["record_id"] = f"{endpoint}:{run_id}:{ordinal}"
            _QUARANTINE_BATCH.append(quarantine)
            QUARANTINE_PATH.parent.mkdir(parents=True, exist_ok=True)
            with QUARANTINE_PATH.open("a", encoding="utf-8") as sink:
                sink.write(json.dumps(quarantine, default=str) + "\n")
            continue
        record = dict(row)
        record["observed_at"] = observed_at
        record["ingestion_run_id"] = run_id
        try:
            validate_record(endpoint, record)
        except ValueError as exc:
            rejected += 1
            quarantine = {"source_name": endpoint, "source_ordinal": ordinal, "raw_payload": row,
                "rejection_reason": str(exc), "rejected_at": observed_at, "pipeline_run_id": run_id,
                "record_id": f"{endpoint}:{run_id}:{ordinal}"}
            _QUARANTINE_BATCH.append(quarantine)
            QUARANTINE_PATH.parent.mkdir(parents=True, exist_ok=True)
            with QUARANTINE_PATH.open("a", encoding="utf-8") as sink:
                sink.write(json.dumps(quarantine, default=str) + "\n")
            continue
        accepted += 1
        yield record
    LOG.info("source=%s accepted=%d rejected=%d observed_at=%s", endpoint, accepted, rejected, observed_at)


@dlt.resource(name="stations_gbfs", write_disposition="merge", primary_key=["station_id", "ingestion_run_id"])
def get_gbfs_stations():
    yield from _gbfs_rows("station_status")


@dlt.resource(name="station_information", write_disposition="merge", primary_key="station_id")
def get_station_information():
    yield from _gbfs_rows("station_information")


@dlt.resource(name="meteo_open_meteo", write_disposition="merge", primary_key=["time", "ingestion_run_id"])
def get_open_meteo():
    payload = _json(METEO, {"latitude": 38.8951, "longitude": -77.0364,
                            "current": "temperature_2m,precipitation,weather_code",
                            "timezone": "America/New_York"})
    current = payload.get("current")
    if not isinstance(current, dict) or not all(k in current for k in ("time", "temperature_2m", "precipitation", "weather_code")):
        raise ValueError("Open-Meteo current payload is missing required fields")
    _, run_id = _observation_context()
    record = {**current, "ingestion_run_id": run_id}
    try:
        validate_record("open_meteo", record)
    except ValueError as exc:
        quarantine = {"source_name": "open_meteo", "source_ordinal": 0, "raw_payload": current,
            "rejection_reason": str(exc), "rejected_at": datetime.now(timezone.utc).isoformat(),
            "pipeline_run_id": run_id, "record_id": f"open_meteo:{run_id}:0"}
        _QUARANTINE_BATCH.append(quarantine)
        QUARANTINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with QUARANTINE_PATH.open("a", encoding="utf-8") as sink:
            sink.write(json.dumps(quarantine, default=str) + "\n")
        LOG.error("Open-Meteo record quarantined: %s", exc)
        return
    yield record


@dlt.source
def velos_meteo_source():
    return [get_gbfs_stations(), get_station_information(), get_open_meteo()]


def run_ingestion() -> Any:
    _QUARANTINE_BATCH.clear()
    os.environ.setdefault("OBSERVED_AT", datetime.now(timezone.utc).isoformat())
    os.environ.setdefault("INGESTION_RUN_ID", os.environ["OBSERVED_AT"])
    db_path = duckdb_path()
    destination = dlt.destinations.duckdb(credentials=db_path)
    pipeline = dlt.pipeline(pipeline_name="velos_meteo_pipeline", destination=destination, dataset_name="raw_data")
    result = pipeline.run(velos_meteo_source())
    if _QUARANTINE_BATCH:
        quarantine_result = pipeline.run(
            _QUARANTINE_BATCH,
            table_name="quarantine_records",
            write_disposition="merge",
            primary_key="record_id",
        )
        LOG.info("dlt quarantine load completed: %s", quarantine_result)
    LOG.info("dlt load completed: %s", result)
    return result


if __name__ == "__main__":
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    run_ingestion()

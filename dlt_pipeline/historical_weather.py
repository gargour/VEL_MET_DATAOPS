"""Partitioned Open-Meteo ERA5 historical backfill for Washington, DC."""
from __future__ import annotations

import argparse
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
from dlt_pipeline.contracts import validate_record
from dlt_pipeline.config import duckdb_path

LOG = logging.getLogger("vel_met.weather_history")
URL = "https://archive-api.open-meteo.com/v1/archive"
LOCAL_TIMEZONE = ZoneInfo("America/New_York")


def fetch_period(start: date, end: date):
    if end < start:
        raise ValueError("end date must be on or after start date")
    cursor = start
    while cursor <= end:
        period_end = min(cursor + timedelta(days=30), end)
        response = requests.get(URL, params={
            "latitude": 38.8951, "longitude": -77.0364,
            # The archive API applies one UTC offset to an entire response by
            # default. Fetch a one-day buffer and select by DST-aware local date.
            "start_date": (cursor - timedelta(days=1)).isoformat(),
            "end_date": (period_end + timedelta(days=1)).isoformat(),
            "hourly": "temperature_2m,precipitation,weather_code",
            "timezone": "America/New_York", "timeformat": "unixtime", "models": "era5",
        }, timeout=(10, 60))
        response.raise_for_status()
        payload = response.json()
        hourly = payload.get("hourly") if isinstance(payload, dict) else None
        fields = ("time", "temperature_2m", "precipitation", "weather_code")
        if not isinstance(hourly, dict) or not all(k in hourly for k in fields):
            raise ValueError("Open-Meteo archive response is missing hourly variables")
        if any(not isinstance(hourly[k], list) for k in fields):
            raise ValueError("Open-Meteo hourly variables must be arrays")
        lengths = {len(hourly[k]) for k in fields}
        if len(lengths) != 1:
            raise ValueError("Open-Meteo hourly arrays have inconsistent lengths")
        if not hourly["time"]:
            raise ValueError(f"Open-Meteo archive returned no hourly rows for {cursor}..{period_end}")
        for values in zip(hourly["time"], hourly["temperature_2m"], hourly["precipitation"], hourly["weather_code"]):
            if not isinstance(values[0], (int, float)):
                raise ValueError("Open-Meteo unixtime values must be numeric epoch seconds")
            local_time = datetime.fromtimestamp(values[0], timezone.utc).astimezone(LOCAL_TIMEZONE)
            if not cursor <= local_time.date() <= period_end:
                continue
            record = {"time": local_time.isoformat(), "temperature_2m": values[1], "precipitation": values[2],
                      "weather_code": values[3], "model": "era5"}
            validate_record("historical_weather", record)
            yield record
        LOG.info("Loaded weather partition %s..%s rows=%d", cursor, period_end, next(iter(lengths), 0))
        cursor = period_end + timedelta(days=1)


def backfill(start: date, end: date):
    import dlt

    destination = dlt.destinations.duckdb(credentials=duckdb_path())
    pipeline = dlt.pipeline(pipeline_name="vel_met_weather_history", destination=destination, dataset_name="raw_data")
    resource = dlt.resource(
        fetch_period(start, end),
        name="historical_weather",
        columns={
            "time": {"data_type": "timestamp", "nullable": False},
            "temperature_2m": {"data_type": "double", "nullable": True},
            "precipitation": {"data_type": "double", "nullable": True},
            "weather_code": {"data_type": "bigint", "nullable": True},
            "model": {"data_type": "text", "nullable": False},
        },
        write_disposition="merge",
        primary_key="time",
    )
    return pipeline.run(resource)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", type=date.fromisoformat, required=True)
    parser.add_argument("--end-date", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(backfill(args.start_date, args.end_date))


if __name__ == "__main__":
    main()

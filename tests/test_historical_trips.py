import hashlib
import json
import zipfile
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from dlt_pipeline.historical_trips import iter_archive, month_keys, normalize_row
from dlt_pipeline.historical_weather import fetch_period


def test_legacy_row_gets_repeatable_trip_id_and_provenance():
    row = {"Duration": "600", "Start date": "2020-01-01 08:00", "End date": "2020-01-01 08:10",
           "Start station number": "10", "End station number": "11", "Member type": "Registered"}
    first = normalize_row(row, "2020.zip", 7)
    assert first == normalize_row(row, "2020.zip", 7)
    assert first["ride_id"] == hashlib.sha256(b"2020.zip:7").hexdigest()
    assert first["duration_seconds"] == 600
    assert first["source_line_number"] == 7


def test_modern_ride_id_is_preserved():
    row = {"ride_id": "abc", "started_at": "2025-01-01T08:00:00", "duration": "60"}
    assert normalize_row(row, "jan.zip", 2)["ride_id"] == "abc"


def test_legacy_us_date_and_modern_duration_are_normalized():
    row = {"Start date": "1/2/2020 8:00", "End date": "1/2/2020 8:10", "Member type": "Registered"}
    result = normalize_row(row, "legacy.zip", 4)
    assert result["started_at"] == "2020-01-02 08:00:00"
    assert result["duration_seconds"] == 600


def test_missing_required_timestamp_rejected():
    with pytest.raises(ValueError, match="start timestamp"):
        normalize_row({"Duration": "20"}, "bad.csv", 2)


def test_archive_streams_rows(tmp_path):
    archive_path = tmp_path / "sample.zip"
    with zipfile.ZipFile(archive_path, "w") as zf:
        zf.writestr("rides.csv", "Duration,Start date,End date\n60,2024-01-01 08:00,2024-01-01 08:01\n")
    records = list(iter_archive(archive_path, "sample.zip"))
    assert len(records) == 1
    assert records[0]["source_file"] == "sample.zip::rides.csv"


def test_month_selection_respects_requested_range():
    keys = ["202401-capitalbikeshare-tripdata.zip", "202402-capitalbikeshare-tripdata.zip",
            "202403-capitalbikeshare-tripdata.zip"]
    assert month_keys(keys, date(2024, 2, 1), date(2024, 2, 29)) == [keys[1]]


def test_iter_archive_filters_by_inclusive_trip_dates(tmp_path):
    archive_path = tmp_path / "sample.zip"
    with zipfile.ZipFile(archive_path, "w") as zf:
        zf.writestr("rides.csv", "Duration,Start date,End date\n60,1/1/2024 08:00,1/1/2024 08:01\n60,1/2/2024 08:00,1/2/2024 08:01\n")
    records = list(iter_archive(archive_path, "sample.zip", date(2024, 1, 2), date(2024, 1, 2)))
    assert len(records) == 1
    assert records[0]["started_at"].startswith("2024-01-02")


def test_historical_rejection_jsonl_keeps_stable_provenance(monkeypatch, tmp_path):
    archive_path = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive_path, "w") as zf:
        zf.writestr("rides.csv", "Duration,Start date\n60,\n")
    monkeypatch.setattr("dlt_pipeline.historical_trips.DATA_DIR", tmp_path)
    rejected = []
    assert list(iter_archive(archive_path, "bad.zip", stats={}, quarantined=rejected)) == []
    line = (tmp_path / "quarantine_records.jsonl").read_text(encoding="utf-8").strip()
    record = json.loads(line)
    assert record["record_id"] == rejected[0]["record_id"]
    assert record["source_file"] == "bad.zip::rides.csv"
    assert record["source_line_number"] == 2
    assert record["rejection_reason"] == "missing start timestamp"


def test_historical_weather_uses_bounded_partitions_and_contract(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"hourly": {"time": [int(datetime(2024, 1, 1, 13, tzinfo=timezone.utc).timestamp())], "temperature_2m": [1.0],
                "precipitation": [0.0], "weather_code": [0]}}

    def fake_get(url, params, timeout):
        calls.append(params)
        return Response()

    monkeypatch.setattr("dlt_pipeline.historical_weather.requests.get", fake_get)
    rows = list(fetch_period(date(2024, 1, 1), date(2024, 2, 1)))
    assert len(calls) == 2
    assert calls[0]["models"] == "era5"
    assert calls[0]["hourly"] == "temperature_2m,precipitation,weather_code"
    assert calls[0]["timezone"] == "America/New_York"
    assert calls[0]["timeformat"] == "unixtime"
    assert all(row["model"] == "era5" for row in rows)


def test_historical_weather_uses_dst_aware_local_hour_coordinates(monkeypatch):
    start = int(datetime(2024, 3, 10, 5, tzinfo=timezone.utc).timestamp())
    end = int(datetime(2024, 3, 11, 4, tzinfo=timezone.utc).timestamp())
    epochs = list(range(start, end + 1, 3600))

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"hourly": {"time": epochs, "temperature_2m": [1.0] * len(epochs),
                "precipitation": [0.0] * len(epochs), "weather_code": [0] * len(epochs)}}

    monkeypatch.setattr("dlt_pipeline.historical_weather.requests.get", lambda *args, **kwargs: Response())
    rows = list(fetch_period(date(2024, 3, 10), date(2024, 3, 10)))
    local_times = [datetime.fromisoformat(row["time"]) for row in rows]
    assert len(rows) == 23
    assert {value.hour for value in local_times} == set(range(24)) - {2}
    assert next(value for value in local_times if value.hour == 1).utcoffset().total_seconds() == -18000
    assert next(value for value in local_times if value.hour == 3).utcoffset().total_seconds() == -14400
    assert ZoneInfo("America/New_York").key == "America/New_York"


def test_historical_weather_rejects_missing_or_misaligned_variables(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def __init__(self, hourly):
            self.hourly = hourly

        def json(self):
            return {"hourly": self.hourly}

    base = {"time": [int(datetime(2024, 1, 1, 13, tzinfo=timezone.utc).timestamp())], "temperature_2m": [1.0],
            "precipitation": [0.0], "weather_code": [0]}
    monkeypatch.setattr("dlt_pipeline.historical_weather.requests.get",
                        lambda *args, **kwargs: Response({k: v for k, v in base.items() if k != "precipitation"}))
    with pytest.raises(ValueError, match="missing hourly variables"):
        list(fetch_period(date(2024, 1, 1), date(2024, 1, 1)))

    misaligned = {**base, "weather_code": []}
    monkeypatch.setattr("dlt_pipeline.historical_weather.requests.get",
                        lambda *args, **kwargs: Response(misaligned))
    with pytest.raises(ValueError, match="inconsistent lengths"):
        list(fetch_period(date(2024, 1, 1), date(2024, 1, 1)))

import hashlib
import zipfile
from datetime import date

import duckdb
import dlt.common.runtime.run_context as dlt_run_context

import dlt_pipeline.historical_trips as historical_trips
import dlt_pipeline.historical_weather as historical_weather
import dlt_pipeline.ingestion as ingestion


def configure_dlt_tmp(monkeypatch, tmp_path):
    dlt_data = tmp_path / "dlt_data"
    dlt_data.mkdir()
    monkeypatch.setenv("DLT_DATA_DIR", str(dlt_data))
    monkeypatch.setenv("DLT_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("DLT_TELEMETRY_ENABLED", "false")
    monkeypatch.setattr(dlt_run_context, "global_dir", lambda: str(dlt_data))


def test_live_dlt_sources_replay_to_same_logical_rows(monkeypatch, tmp_path):
    configure_dlt_tmp(monkeypatch, tmp_path)
    db_path = tmp_path / "current.duckdb"
    monkeypatch.setenv("DUCKDB_PATH", str(db_path))
    monkeypatch.setenv("OBSERVED_AT", "2026-12-08T12:00:00+00:00")
    monkeypatch.setenv("INGESTION_RUN_ID", "fixed-replay-run")
    payloads = {
        "status": {"data": {"stations": [
            {"station_id": "s1", "num_bikes_available": 3, "num_docks_available": 7,
             "is_installed": 1, "is_renting": 1, "is_returning": 1, "last_reported": 1796740800},
            {"station_id": "bad-station", "num_bikes_available": -1},
        ]}},
        "information": {"data": {"stations": [{"station_id": "s1", "name": "Station One",
            "lat": 38.9, "lon": -77.0, "capacity": 10}]}},
        "weather": {"current": {"time": "2026-12-08T12:00", "temperature_2m": 4.0,
            "precipitation": 0.0, "weather_code": 1}},
    }
    def fake_json(url, params=None):
        if "station_status" in url:
            return payloads["status"]
        if "station_information" in url:
            return payloads["information"]
        assert params["timezone"] == "America/New_York"
        return payloads["weather"]

    monkeypatch.setattr(ingestion, "_json", fake_json)

    ingestion.run_ingestion()
    ingestion.run_ingestion()

    with duckdb.connect(str(db_path), read_only=True) as con:
        for table, key in (("stations_gbfs", "(station_id, ingestion_run_id)"),
                           ("station_information", "station_id"),
                           ("meteo_open_meteo", "(time, ingestion_run_id)")):
            total, distinct = con.execute(
                f'SELECT count(*), count(DISTINCT {key}) FROM raw_data."{table}"'
            ).fetchone()
            assert (total, distinct) == (1, 1)
        quarantined, unique_rejections = con.execute(
            "SELECT count(*), count(DISTINCT record_id) FROM raw_data.quarantine_records"
        ).fetchone()
        assert (quarantined, unique_rejections) == (1, 1)
        assert "non-negative" in con.execute(
            "SELECT rejection_reason FROM raw_data.quarantine_records"
        ).fetchone()[0]


def test_historical_dlt_replay_is_manifest_idempotent(monkeypatch, tmp_path):
    configure_dlt_tmp(monkeypatch, tmp_path)
    db_path = tmp_path / "historical.duckdb"
    monkeypatch.setenv("DUCKDB_PATH", str(db_path))
    archive = tmp_path / "202501-capitalbikeshare-tripdata.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("rides.csv", "ride_id,started_at,ended_at,duration_seconds,start_station_id,end_station_id,member_type\n"
            "ride-a,2025-01-02 08:00:00,2025-01-02 08:10:00,600,1,2,Member\n"
            "ride-b,2025-01-03 09:00:00,2025-01-03 09:12:00,720,2,3,Casual\n")
    manifest_dir = tmp_path / "historical_cache"
    monkeypatch.setattr(historical_trips, "DATA_DIR", manifest_dir)
    monkeypatch.setattr(historical_trips, "MANIFEST", manifest_dir / "manifest.json")
    monkeypatch.setattr(historical_trips, "list_archive_keys", lambda: [archive.name])
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    monkeypatch.setattr(historical_trips, "download_archive", lambda key: (archive, digest))

    first = historical_trips.backfill(date(2025, 1, 1), date(2025, 1, 31))
    replay = historical_trips.backfill(date(2025, 1, 1), date(2025, 1, 31))

    assert (first["rows"], first["rejected_rows"], replay["skipped"]) == (2, 0, 1)
    with duckdb.connect(str(db_path), read_only=True) as con:
        total, distinct = con.execute(
            "SELECT count(*), count(DISTINCT ride_id) FROM raw_data.capital_bikeshare_trips"
        ).fetchone()
        assert (total, distinct) == (2, 2)
        assert con.execute(
            "SELECT count(DISTINCT source_file), min(source_line_number), max(source_line_number) "
            "FROM raw_data.capital_bikeshare_trips"
        ).fetchone() == (1, 2, 3)


def test_historical_weather_dlt_merge_keeps_one_row_per_hour(monkeypatch, tmp_path):
    configure_dlt_tmp(monkeypatch, tmp_path)
    db_path = tmp_path / "weather.duckdb"
    monkeypatch.setenv("DUCKDB_PATH", str(db_path))
    rows = [{"time": "2025-01-02T08:00", "temperature_2m": 2.0,
             "precipitation": 0.0, "weather_code": 1, "model": "era5"}]
    monkeypatch.setattr(historical_weather, "fetch_period", lambda start, end: iter(rows))

    historical_weather.backfill(date(2025, 1, 1), date(2025, 1, 31))
    historical_weather.backfill(date(2025, 1, 1), date(2025, 1, 31))

    with duckdb.connect(str(db_path), read_only=True) as con:
        assert con.execute(
            "SELECT count(*), count(DISTINCT time) FROM raw_data.historical_weather"
        ).fetchone() == (1, 1)
        weather_columns = {row[0]: row[1] for row in con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema='raw_data' AND table_name='historical_weather'"
        ).fetchall()}
        assert weather_columns["temperature_2m"] == "DOUBLE"
        assert weather_columns["precipitation"] == "DOUBLE"
        assert weather_columns["weather_code"] == "BIGINT"

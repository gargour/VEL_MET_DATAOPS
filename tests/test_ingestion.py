import importlib.util
import os
import sys
import types
from pathlib import Path

import pytest
from dlt_pipeline.config import duckdb_path


def load_ingestion(monkeypatch):
    fake_dlt = types.SimpleNamespace(
        resource=lambda **kwargs: (lambda function: function),
        source=lambda function: function,
        pipeline=lambda **kwargs: None,
    )
    monkeypatch.setitem(sys.modules, "dlt", fake_dlt)
    path = Path(__file__).resolve().parents[1] / "dlt_pipeline" / "ingestion.py"
    spec = importlib.util.spec_from_file_location("ingestion_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_gbfs_observation_time_is_distinct_and_replay_stable(monkeypatch, tmp_path):
    module = load_ingestion(monkeypatch)
    monkeypatch.setenv("OBSERVED_AT", "2026-01-01T10:00:00+00:00")
    monkeypatch.setenv("INGESTION_RUN_ID", "run-1")
    module._json = lambda *args, **kwargs: {"data": {"stations": [{"station_id": "s1", "num_bikes_available": 3,
        "num_docks_available": 7, "is_installed": 1, "is_renting": 1, "is_returning": 1, "last_reported": 1735725000}]}}
    first = list(module._gbfs_rows("station_status"))
    replay = list(module._gbfs_rows("station_status"))
    assert first == replay
    assert first[0]["last_reported"] != first[0]["observed_at"]
    assert first[0]["observed_at"] == "2026-01-01T10:00:00+00:00"
    assert first[0]["ingestion_run_id"] == "run-1"


def test_invalid_station_row_goes_to_quarantine(monkeypatch, tmp_path):
    module = load_ingestion(monkeypatch)
    monkeypatch.setenv("OBSERVED_AT", "2026-01-01T10:00:00+00:00")
    monkeypatch.setenv("INGESTION_RUN_ID", "run-2")
    monkeypatch.setattr(module, "QUARANTINE_PATH", tmp_path / "quarantine.jsonl")
    module._QUARANTINE_BATCH.clear()
    module._json = lambda *args, **kwargs: {"data": {"stations": [{"station_id": "s1", "num_bikes_available": -1}]}}
    assert list(module._gbfs_rows("station_status")) == []
    assert len(module._QUARANTINE_BATCH) == 1
    assert "non-negative" in module._QUARANTINE_BATCH[0]["rejection_reason"]
    assert (tmp_path / "quarantine.jsonl").exists()


def test_json_http_errors_propagate(monkeypatch):
    module = load_ingestion(monkeypatch)

    class Response:
        def raise_for_status(self):
            raise module.requests.HTTPError("unavailable")

    class Session:
        def get(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(module, "_session", lambda: Session())
    with pytest.raises(module.requests.HTTPError):
        module._json("https://example.invalid")


def test_duckdb_path_is_resolved_once_for_all_clients(monkeypatch, tmp_path):
    monkeypatch.setenv("DUCKDB_PATH", str(tmp_path / "warehouse.duckdb"))
    path = duckdb_path()
    assert Path(path).is_absolute()
    assert path == os.environ["DUCKDB_PATH"]

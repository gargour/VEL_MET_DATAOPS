"""Prefect 3 pipeline flow, scheduled deployment target, and backfill entrypoint."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time
import uuid
import json
from datetime import datetime, timezone
from pathlib import Path

import requests
from prefect import flow, task
from prefect.logging import get_run_logger
from dlt_pipeline.config import duckdb_path as resolve_duckdb_path


def dbt_executable() -> str:
    executable = shutil.which("dbt")
    if executable:
        return executable
    name = "dbt.exe" if os.name == "nt" else "dbt"
    candidate = Path(sys.executable).resolve().parent / name
    if candidate.is_file():
        return str(candidate)
    raise FileNotFoundError("dbt executable is not available on PATH or beside the active Python")
@task(name="validate_configuration")
def validate_configuration() -> str:
    return resolve_duckdb_path()


@task(name="ingest_current_sources", retries=3, retry_delay_seconds=30)
def ingest_current_sources() -> None:
    logger = get_run_logger()
    logger.info("Running current GBFS and Open-Meteo ingestion")
    subprocess.run([sys.executable, "-m", "dlt_pipeline.ingestion"], check=True, env=os.environ.copy())


@task(name="ingest_historical_trips", retries=2, retry_delay_seconds=60)
def ingest_historical_trips(start_date: str | None = None, end_date: str | None = None) -> None:
    if not start_date or not end_date:
        return
    subprocess.run([sys.executable, "-m", "dlt_pipeline.historical_trips", "--start-date", start_date, "--end-date", end_date], check=True, env=os.environ.copy())
    subprocess.run([sys.executable, "-m", "dlt_pipeline.historical_weather", "--start-date", start_date, "--end-date", end_date], check=True, env=os.environ.copy())


@task(name="dbt_build", retries=1, retry_delay_seconds=30)
def dbt_build(start_date: str | None = None, end_date: str | None = None) -> None:
    if not (start_date and end_date):
        subprocess.run([dbt_executable(), "source", "freshness", "--project-dir", "dbt_transform", "--profiles-dir", "dbt_transform"], check=True, env=os.environ.copy())
    command = [dbt_executable(), "build", "--project-dir", "dbt_transform", "--profiles-dir", "dbt_transform"]
    if start_date and end_date:
        command.extend(["--select", "+fct_trips", "+fct_meteo",
                        "--vars", json.dumps({"backfill_start": start_date, "backfill_end": end_date})])
    subprocess.run(command, check=True, env=os.environ.copy())


@task(name="publish_runtime_metrics")
def publish_runtime_metrics(db_path: str) -> None:
    import duckdb
    con = duckdb.connect(db_path, read_only=True)
    try:
        raw_tables = {row[0] for row in con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw_data'"
        ).fetchall()}
        mart_tables = {row[0] for row in con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main_marts'"
        ).fetchall()}
        raw_rows = {
            table: con.execute(f'SELECT count(*) FROM raw_data."{table}"').fetchone()[0]
            for table in ("stations_gbfs", "station_information", "meteo_open_meteo", "capital_bikeshare_trips", "historical_weather")
            if table in raw_tables
        }
        published_rows = {
            table: con.execute(f'SELECT count(*) FROM main_marts."{table}"').fetchone()[0]
            for table in ("fct_stations_status", "fct_trips", "fct_meteo")
            if table in mart_tables
        }
        rejected_rows = 0
        if "quarantine_records" in raw_tables:
            rejected_rows = con.execute('SELECT count(*) FROM raw_data."quarantine_records"').fetchone()[0]
        freshness = {}
        freshness_queries = {
            "stations_gbfs": 'SELECT max(try_cast(observed_at AS timestamptz)) FROM raw_data."stations_gbfs"',
            "meteo_open_meteo": "SELECT max(timezone('America/New_York', try_cast(time AS timestamp))) FROM raw_data.\"meteo_open_meteo\"",
        }
        now = datetime.now(timezone.utc)
        for source, query in freshness_queries.items():
            if source not in raw_tables:
                continue
            latest = con.execute(query).fetchone()[0]
            if latest:
                if latest.tzinfo is None:
                    latest = latest.replace(tzinfo=timezone.utc)
                freshness[source] = max((now - latest).total_seconds(), 0)
    finally:
        con.close()
    state_path = Path(os.getenv("METRICS_STATE_PATH", "data/metrics_state.json"))
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = {}
    if state_path.exists():
        try:
            previous = json.loads(state_path.read_text(encoding="utf-8"))
            state = previous if isinstance(previous, dict) else {}
        except (ValueError, OSError):
            state = {}
    state.update({
        "ingested_rows": raw_rows,
        "published_rows": published_rows,
        "rejected_rows": rejected_rows,
        "source_freshness_seconds": freshness,
    })
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def notify_failure(flow, flow_run, state):
    webhook = os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("SLACK_WEBHOOK_URL")
    if not webhook:
        return
    try:
        body = {"content": f"VEL_MET_DATAOPS flow failed: {flow_run.name}"} if "discord" in webhook else {"text": f"VEL_MET_DATAOPS flow failed: {flow_run.name}"}
        requests.post(webhook, json=body, timeout=10).raise_for_status()
    except requests.RequestException as exc:
        logging.getLogger(__name__).warning(
            "Failure notification delivery failed for flow run %s (%s)",
            flow_run.name,
            type(exc).__name__,
        )


@flow(name="vel_met_data_current", on_failure=[notify_failure], log_prints=True)
def vel_met_data_current() -> None:
    logger = get_run_logger()
    began = time.monotonic()
    failed = False
    os.environ.setdefault("OBSERVED_AT", datetime.now(timezone.utc).isoformat())
    os.environ.setdefault("INGESTION_RUN_ID", f"prefect-{uuid.uuid4().hex}")
    try:
        db_path = validate_configuration()
        ingest_current_sources()
        dbt_build()
        publish_runtime_metrics(db_path)
        logger.info("Pipeline completed successfully")
    except Exception:
        failed = True
        raise
    finally:
        prior = {}
        state_path = Path(os.getenv("METRICS_STATE_PATH", "data/metrics_state.json"))
        state_path.parent.mkdir(parents=True, exist_ok=True)
        if state_path.exists():
            try:
                prior = json.loads(state_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                prior = {}
        if not isinstance(prior, dict):
            prior = {}
        prior.update({
            "duration_seconds": time.monotonic() - began,
            "last_success_timestamp": time.time() if not failed else prior.get("last_success_timestamp", 0),
            "failure_total": int(prior.get("failure_total", 0)) + int(failed),
        })
        state_path.write_text(json.dumps(prior, indent=2), encoding="utf-8")


@flow(name="vel_met_data_historical_backfill", on_failure=[notify_failure], log_prints=True)
def vel_met_data_historical_backfill(start_date: str, end_date: str) -> None:
    """Run an explicitly requested historical backfill and its dbt refresh."""
    db_path = validate_configuration()
    ingest_historical_trips(start_date, end_date)
    dbt_build(start_date, end_date)
    publish_runtime_metrics(db_path)


if __name__ == "__main__":
    vel_met_data_current()

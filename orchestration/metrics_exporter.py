"""Expose persisted pipeline metrics without opening the DuckDB file."""
import json
import os
import time
from pathlib import Path

from prometheus_client import Counter, Gauge, start_http_server

STATE = Path(os.getenv("METRICS_STATE_PATH", "/metrics/metrics_state.json"))
ROWS = Gauge("dataops_ingested_rows_total", "Current rows in raw source tables", ["source"])
REJECTED = Gauge("dataops_rejected_rows_total", "Current quarantined input rows")
PUBLISHED = Gauge("dataops_published_rows", "Current row count by published mart", ["model"])
QUALITY_FAILURES = Gauge("dataops_quality_test_failures", "Fail/error statuses in latest dbt run results")
FRESHNESS = Gauge("dataops_source_freshness_seconds", "Seconds since source timestamp", ["source"])
DURATION = Gauge("dataops_pipeline_duration_seconds", "Most recent full flow runtime")
LAST_SUCCESS = Gauge("dataops_last_success_timestamp_seconds", "Unix timestamp of last successful full flow")
FAILURES = Counter("dataops_pipeline_failures_total", "Failed full flow runs")
FAILURE_TOTAL = 0


def collect() -> None:
    """Publish the last persisted snapshot; this process never opens DuckDB."""
    global FAILURE_TOTAL
    if STATE.exists():
        try:
            state = json.loads(STATE.read_text(encoding="utf-8"))
            for source, count in state.get("ingested_rows", {}).items():
                ROWS.labels(source).set(float(count))
            for model, count in state.get("published_rows", {}).items():
                PUBLISHED.labels(model).set(float(count))
            REJECTED.set(float(state.get("rejected_rows", 0)))
            for source, seconds in state.get("source_freshness_seconds", {}).items():
                FRESHNESS.labels(source).set(float(seconds))
            DURATION.set(float(state.get("duration_seconds", 0)))
            LAST_SUCCESS.set(float(state.get("last_success_timestamp", 0)))
            reported = int(state.get("failure_total", 0))
            if reported > FAILURE_TOTAL:
                FAILURES.inc(reported - FAILURE_TOTAL)
                FAILURE_TOTAL = reported
        except (ValueError, OSError, TypeError, AttributeError):
            pass
    result_file = Path(os.getenv("DBT_RUN_RESULTS_PATH", "/app/dbt_transform/target/run_results.json"))
    if result_file.exists():
        try:
            results = json.loads(result_file.read_text(encoding="utf-8"))
            failures = sum(result.get("status") in {"fail", "error"} for result in results.get("results", []))
            QUALITY_FAILURES.set(failures)
        except (ValueError, OSError, TypeError):
            pass


if __name__ == "__main__":
    start_http_server(int(os.getenv("METRICS_PORT", "8000")), addr="0.0.0.0")
    while True:
        collect()
        time.sleep(30)

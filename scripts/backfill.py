"""Run a date-bounded historical backfill and build only affected dbt models/tests."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dlt_pipeline.historical_trips import backfill as backfill_trips  # noqa: E402
from dlt_pipeline.historical_weather import backfill as backfill_weather  # noqa: E402
from dlt_pipeline.config import duckdb_path  # noqa: E402


def dbt_command() -> list[str]:
    """Resolve dbt from PATH or from the active Python environment on Windows."""
    executable = shutil.which("dbt")
    if not executable:
        name = "dbt.exe" if os.name == "nt" else "dbt"
        candidate = Path(sys.executable).resolve().parent / name
        if candidate.is_file():
            executable = str(candidate)
    if not executable:
        raise FileNotFoundError("dbt executable is not available on PATH or beside the active Python")
    return [executable]


def trip_volume_report(database: str) -> dict[str, dict[str, int]]:
    """Return read-only trip row, distinct-key, and duplicate counts by ELT layer."""
    relations = {
        "raw": "raw_data.capital_bikeshare_trips",
        "staging": "main_staging.stg_trips",
        "intermediate": "main_intermediate.int_trip_enriched",
        "mart": "main_marts.fct_trips",
    }
    result = {}
    with duckdb.connect(database, read_only=True) as con:
        escaped_path = database.replace("'", "''")
        con.execute(f"ATTACH '{escaped_path}' AS vel_met (READ_ONLY)")
        present = {f"{row[0]}.{row[1]}" for row in con.execute(
            "select table_schema, table_name from information_schema.tables "
            "where table_catalog = 'vel_met'"
        ).fetchall()}
        for layer, relation in relations.items():
            if relation not in present:
                result[layer] = {"rows": 0, "distinct_ride_ids": 0, "duplicate_ride_ids": 0}
                continue
            rows, distinct = con.execute(
                f"select count(*), count(distinct ride_id) from vel_met.{relation}"
            ).fetchone()
            result[layer] = {"rows": rows, "distinct_ride_ids": distinct,
                             "duplicate_ride_ids": rows - distinct}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", required=True, type=date.fromisoformat)
    parser.add_argument("--end-date", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    if args.end_date < args.start_date:
        parser.error("--end-date must be on or after --start-date")
    database = duckdb_path()
    print(json.dumps(backfill_trips(args.start_date, args.end_date), indent=2))
    print(backfill_weather(args.start_date, args.end_date))
    subprocess.run([*dbt_command(), "build", "--project-dir", "dbt_transform", "--profiles-dir", "dbt_transform",
                    "--select", "+fct_trips", "+fct_meteo",
                    "--vars", json.dumps({"backfill_start": args.start_date.isoformat(), "backfill_end": args.end_date.isoformat()})],
                   check=True, env=os.environ.copy())
    print(json.dumps({"trip_volume_by_layer": trip_volume_report(database)}, indent=2))


if __name__ == "__main__":
    main()

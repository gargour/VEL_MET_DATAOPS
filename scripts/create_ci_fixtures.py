"""Create tiny deterministic DuckDB source tables for offline dbt CI."""
import os
from pathlib import Path

import duckdb

path = os.environ.get("DUCKDB_PATH", "ci.duckdb")
Path(path).parent.mkdir(parents=True, exist_ok=True)
con = duckdb.connect(path)
con.execute("create schema if not exists raw_data")
con.execute("""create or replace table raw_data.stations_gbfs (
 station_id varchar, num_bikes_available integer, num_docks_available integer,
 is_installed integer, is_renting integer, is_returning integer, last_reported bigint,
 observed_at timestamptz, ingestion_run_id varchar)""")
con.execute("insert into raw_data.stations_gbfs values ('station-1', 4, 6, 1, 1, 1, 1736150400, now(), 'ci-run')")
con.execute("""create or replace table raw_data.station_information
 (station_id varchar, name varchar, lat double, lon double, capacity integer)""")
con.execute("insert into raw_data.station_information values ('station-1', 'Sample station', 38.9, -77.0, 10)")
con.execute("""create or replace table raw_data.meteo_open_meteo
 (time varchar, temperature_2m double, precipitation double, weather_code integer, ingestion_run_id varchar)""")
con.execute("insert into raw_data.meteo_open_meteo values ('2025-01-06T08:00', 2.0, 0.0, 1, 'ci-run')")
con.execute("""create or replace table raw_data.historical_weather
 (time varchar, temperature_2m double, precipitation double, weather_code integer, model varchar)""")
con.execute("insert into raw_data.historical_weather values ('2025-01-06 08:00', 2.0, 0.0, 1, 'era5')")
con.execute("""create or replace table raw_data.capital_bikeshare_trips (
 ride_id varchar, duration_seconds bigint, started_at timestamp, ended_at timestamp,
 start_station_id varchar, start_station_name varchar, end_station_id varchar,
 end_station_name varchar, member_type varchar, source_file varchar, source_line_number bigint)""")
con.execute("insert into raw_data.capital_bikeshare_trips values ('ride-1', 600, timestamp '2025-01-06 08:00:00', timestamp '2025-01-06 08:10:00', '1', 'A', '2', 'B', 'Member', 'ci.csv', 2)")
con.close()
print(f"Created offline dbt fixtures in {path}")

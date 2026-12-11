# Idempotence validation

Date: 2026-12-08. Environment: Windows 10, Python 3.11.9, dlt 1.32.0, DuckDB 1.5.6, dbt-core 1.12.6, dbt-duckdb 1.11.1. All tests used isolated temporary DuckDB files and controlled API/ZIP fixtures. No operational database or public historical data was modified.

## Existing January 2024 database verification

At the user's direction, `velos_meteo_pipeline.duckdb` was inspected read-only before changes. The backfill manifest already marks the January 2024 archive as loaded, so no historical loader was rerun and no archive was downloaded. The manifest has remained unchanged.

| Check | Before dbt build | After normal dbt build |
|---|---:|---:|
| `raw_data.capital_bikeshare_trips` rows / distinct IDs / duplicates | 238,834 / 238,834 / 0 | 238,834 / 238,834 / 0 |
| `main_marts.fct_trips` rows / distinct IDs / duplicates | 238,834 / 238,834 / 0 | 238,834 / 238,834 / 0 |
| Bidirectional Raw-vs-Mart ride ID set difference | 0 | 0 |

The manifest entry is `202401-capitalbikeshare-tripdata.zip`, status `loaded`, range `2024-01-01..2024-01-31`, 238,834 accepted/raw rows, 0 rejected, SHA-256 `48d11e148db00bd53c47fe419b166f37862faefac61a1ce9503b87017573ed34`. Its local downloaded archive is retained. This proves exact replay safety from the loaded-range manifest, and it confirms the current mart corresponds exactly to Raw. The dbt refresh here is not itself a backfill replay.

The same database's weather table has 744 rows and 744 distinct timestamps. Actual raw columns are `time`, `temperature_2m`, `model`, `_dlt_load_id`, `_dlt_id`; `precipitation` and `weather_code` are absent. Staging and mart preserve 744 weather rows and expose the two unavailable values as NULL.

## Replay contracts

| Dataset | Definition of identical replay | Logical key / expected result |
|---|---|---|
| GBFS station status | Same response, same UTC `OBSERVED_AT`, same `INGESTION_RUN_ID` | `(station_id, ingestion_run_id)`; one row per station/campaign |
| GBFS station information | Same station information payload | `station_id`; merge updates that station |
| Current Open-Meteo | Same current timestamp and run ID | `(time, ingestion_run_id)` |
| Current quarantine | Same rejected row, source ordinal, and run ID | Deterministic `record_id`; one raw quarantine record per rejection identity |
| Historical trips | Same archive bytes/key, CSV member, row number, and date range | Source `ride_id`, or SHA-256 of archive/member and line; manifest skips a completed identical range |
| Historical weather | Same hourly period and model response | `time`; one raw row per hour |
| dbt `fct_trips` | Same raw trip inputs and same backfill bounds | `unique_key=ride_id`, `delete+insert`; stable fact key set |

New GBFS campaigns intentionally have a different run ID and append new snapshots; that is not an identical replay.

## Measured executions

1. `pytest -q tests/test_dlt_runtime_idempotence.py`: **3 passed**. This file invokes actual dlt/DuckDB with API mocks and a generated ZIP in pytest temporary directories.
2. Current sources: ran `run_ingestion()` twice with a fixed observation/run ID. `raw_data.stations_gbfs`, `raw_data.station_information`, and `raw_data.meteo_open_meteo` each remained at 1 row, 1 distinct logical key, 0 duplicate keys. The invalid GBFS record was present once in `raw_data.quarantine_records`, with its rejection reason; the second run did not increase that count.
3. Historical trips: first local ZIP fixture backfill returned `files=1, rows=2, skipped=0, raw_rows=2, rejected_rows=0`; identical second backfill returned `files=0, rows=0, skipped=1`. DuckDB contained 2 rows, 2 distinct ride IDs, 0 duplicates; provenance identified `202501-capitalbikeshare-tripdata.zip::rides.csv`, source lines 2 and 3.
4. Historical weather: two dlt loads of the same one-row mocked ERA5-Land period left `raw_data.historical_weather` at 1 row / 1 distinct timestamp.
5. dbt incremental test: on a disposable fixture DB, `fct_trips` remained at 1 row / 1 distinct `ride_id` / 0 duplicates after a second successful dbt build. The source row is synthetic QA data and is not part of the project volume claim.
6. Shared-file integration: the mocked current dlt ingestion and `dbt build` ran against the same temporary `data/mission3_dlt_idempotence.duckdb`; build completed 36/36 and mart status contained one snapshot. Historical staging uses empty typed relations when optional historical source tables are not present yet.

Example verification SQL used against isolated test files:

```sql
select count(*), count(distinct (station_id, ingestion_run_id))
from raw_data.stations_gbfs;
select count(*), count(distinct station_id) from raw_data.station_information;
select count(*), count(distinct (time, ingestion_run_id))
from raw_data.meteo_open_meteo;
select count(*), count(distinct record_id) from raw_data.quarantine_records;
select count(*), count(distinct ride_id) from raw_data.capital_bikeshare_trips;
select count(*), count(distinct time) from raw_data.historical_weather;
select count(*), count(distinct ride_id) from main_marts.fct_trips;
```

## Result and limits

**PASS for the exact January manifest replay and Raw/Mart key agreement; PARTIAL for changed archive and late-arriving-row behavior.** The Mission 3 run had not invoked the real backfill command, so the subsequent Mission 4 execution did so after verifying the manifest. No archive download or trip reload occurred because the recorded range was already loaded. Late-arriving trip updates across already-loaded historical ranges and changed archive bytes were not tested against the official source. The current quarantine JSONL is an append-only attempt log, so replay attempts may add repeated JSONL lines even though the raw DuckDB quarantine table merges by stable `record_id`.

## Mission 4 real January replay (2026-12-10)

This later execution supersedes the Mission 3 statement above that a real backfill replay had not been run. Before replay, the manifest already marked `202401-capitalbikeshare-tripdata.zip` loaded for `2024-01-01..2024-01-31`; no archive file download or trip reload was needed. The command returned `files=0, rows=0, skipped=1, raw_rows=0, rejected_rows=0`.

After current ingestion, the trip counts remained 238,834 Raw and 238,834 mart rows, 238,834 distinct IDs in each, zero duplicates, and zero symmetric key difference. The manifest's status, range, 238,834 accepted rows, zero rejected rows, and SHA-256 remained unchanged. The same date range's ERA5 weather was merged more than once by timestamp; the result remained 744 rows / 744 distinct timestamps, zero duplicates, with all 744 temperature, precipitation, and weather-code values non-null. The final full dbt build passed 36/36 without `--full-refresh`.

The ERA5-Land response for this period returned null precipitation and weather codes, so the weather source is now explicitly labelled ERA5. That source-model correction changes weather values from the earlier null-filled ERA5-Land rows while keeping the timestamp key set and row count stable.

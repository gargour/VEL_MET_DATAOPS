# Final data quality report

Audit date: 2026-12-08. All runtime database checks below used temporary DuckDB files and controlled fixtures; none represents public source volume.

## Executed evidence

- Five JSON Schema contracts validate, and pytest exercises record validation, invalid-record quarantine, GBFS timestamp identity, legacy trip normalization, and bounded weather partitions.
- Actual dlt 1.32.0 and DuckDB were exercised with mocked API payloads on a temporary database. Two identical loads kept one row per GBFS station snapshot, station-information key, and Open-Meteo observation key. A negative bike count was written to `raw_data.quarantine_records` with a stable rejection ID and reason; replay did not increase its logical count.
- A local ZIP fixture was loaded through the historical-trip loader and actual dlt. It yielded two deterministic trip keys with archive/member and source line provenance; the second run was skipped by manifest, leaving 2 rows, 2 distinct IDs, 0 duplicates. Historical weather dlt merge replay kept one row for one timestamp.
- dbt 1.12.6 / dbt-duckdb 1.11.1 recognized 13 models, 21 data tests, five sources, and two unit tests. A fixture build completed 36/36; both unit tests passed. A second incremental build left `fct_trips` at 1 fixture row, 1 distinct key, and 0 duplicates.
- The intentional invalid bike fixture caused `no_negative_bike_availability` to fail with one offending row; recreating the temporary fixtures restored a successful build.
- A dbt build on the same temporary DuckDB file that received the mocked DLT ingestion also completed 36/36. A separate current-only database, without historical raw tables, built successfully after optional historical staging relations were handled.

## Limits

No public archive or live API was read. These results prove code behavior against controlled fixtures only; they do not establish public-source schema stability, real-data deduplication, or the million-trip target. No production database or historical dataset was opened or overwritten. See `DATA_VOLUME_REPORT.md`, `IDEMPOTENCE_VALIDATION.md`, and `MISSION3_COMPLIANCE_AUDIT.md` for exact status and commands.

## Mission 4 update — 2026-12-10

The user-designated DuckDB was then accessed explicitly for Mission 4. Live current ingestion succeeded (879 GBFS status rows, 879 station-information rows, 1 Open-Meteo row); a January trip backfill replay was skipped by manifest; and the full dbt build passed 36/36 on that database. Raw/staging/intermediate/mart each contain 238,834 distinct trips, with zero duplicates and exact Raw/Mart key parity. An API model comparison showed ERA5-Land returned null precipitation/weather codes while ERA5 returned values; the loader now uses ERA5, with 744/744 populated weather values of each kind after merge. The one-million-trip target remains unmet. See `MISSION4_DBT_REPAIR_REPORT.md` and the updated `DATA_VOLUME_REPORT.md`.

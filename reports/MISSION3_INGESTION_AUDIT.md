# Mission 3 ingestion and provenance audit

Audit date: 2026-12-08. Environment: Windows 10, Python 3.11.9, dlt 1.32.0, DuckDB 1.5.6. Actual HTTP endpoints were not contacted because outbound TCP was denied; local tests used mocked responses and a controlled ZIP.

## Source-by-source review

| Source | Implementation and checks | Runtime evidence | Remaining limitation |
|---|---|---|---|
| GBFS `station_status` | `_json` uses HTTP status checks, timeout `(5, 30)`, retry adapter (3 total/connect, 2 read; 429/5xx), JSON object/list shape checks, nonnegative count and 0/1 flag checks. `last_reported` remains source epoch; `observed_at` is UTC capture time; `ingestion_run_id` separates campaigns. dlt merge key is `(station_id, ingestion_run_id)`. | Actual dlt/DuckDB replay twice with same mocked payload and campaign kept 1 station row. Negative count was rejected and stored once in DuckDB quarantine with reason and stable ID. | No live feed or feed-header/TTL behavior checked. A new campaign intentionally creates a distinct snapshot. |
| GBFS `station_information` | Same HTTP controls; station ID required; latitude/longitude bounds checked; contract allows nullable name/coordinates/capacity. dlt merge key is `station_id`. | Actual dlt replay twice kept one row for the station key. | No live schema evolution check. |
| Open-Meteo current | Same retried HTTP session; required `current` values checked; JSON Schema validates temperature/precipitation/code. Requested location is Washington, DC and timezone is `America/New_York`, aligned to local trip/reanalysis timestamps; `time` plus run ID is the dlt key. | Actual dlt replay twice kept one row for the mocked timestamp/run key. Test asserts the requested timezone. dbt freshness expression converts this local time to an absolute UTC instant. | No live endpoint response or freshness against real age was checked. |
| Capital Bikeshare historical trips | Public S3 XML listing with HTML index fallback; request timeouts `(10, 120)`; HEAD size check, 2 GiB default archive cap, free-space reserve, streamed ZIP/hash validation, UTF-8 CSV parsing, legacy/current column aliases, inclusive date filter, stable ride ID fallback (archive/member/line), source provenance, manifest and dlt merge on `ride_id`. | Actual dlt loaded a controlled ZIP with two rows; replay was skipped by manifest; 2 distinct keys and lines 2/3 remained. Legacy and modern rows are covered by unit fixtures. | Public listing, sizes, official monthly/yearly header variants, and real archives were not verified. HEAD/GET do not have an internal retry adapter; Prefect retries the combined historical task, while direct CLI errors are returned for manual retry. |
| Open-Meteo ERA5 historical | Requests `temperature_2m`, `precipitation`, `weather_code`; bounded partitions, `America/New_York` timezone, array-length checks, JSON Schema validation, explicit dlt types and merge on `time`. | Mocked partition test verifies API parameters; Mission 4 compared one live day: ERA5 returned 24/24 non-null precipitation and weather codes, while ERA5-Land returned 0/24 for both. | ERA5 has coarser ~25 km grid than ERA5-Land; report it as reanalysis, not a local station measurement. Direct HTTP uses timeout `(10, 60)` but no retry adapter outside Prefect task retry. |

## Validation, lineage, and quarantine

Five JSON Schemas are loaded by `dlt_pipeline.contracts.validate_record`; this is actual record validation in the mocked ingestion and local ZIP tests, not just schema syntax validation. Current GBFS/Open-Meteo records and normalized historical trip/weather records pass through validators. Some schemas allow additional properties; strict upstream column-change detection is therefore not comprehensive.

Current invalid records retain source, ordinal, payload, reason, rejected time, pipeline run, and stable record ID. Historical invalid rows retain archive/member, source line, raw row, reason, rejected time, and deterministic record ID in both JSONL and the raw DuckDB table. A test found that the old concurrent quarantine resource ran before its buffer was populated; ingestion now performs a second ordered dlt load after primary sources. Replaying writes the same DuckDB quarantine identity once. The JSONL remains an append-only attempt log and may contain repeated lines on retries.

GBFS status is current state only; no historical period before actual collection is claimed. Historical trip identities are deterministic for a fixed archive/member/line; if an upstream archive changes bytes or row order, identity semantics may change and were not exercised against the official source.

## Integration correction

The installed dlt 1.32.0 signature rejected `credentials=` on `dlt.pipeline`. All three pipeline constructors now create `dlt.destinations.duckdb(credentials=duckdb_path())` and pass that destination to `dlt.pipeline`. Actual mocked current ingestion, local historical-trip load, and historical-weather load then ran successfully. In this restricted Windows context, dlt tests set a temporary DLT data directory because the default user-home writability probe could not create its test file; this is an environment setting, not a change to project credentials.

## Actions remaining

With outbound network access, fetch only the requested month after inspecting archive keys, sizes, disk space, and CSV members; compare the official source rows to the manifest and contracts; replay the same dates and query raw/staging/intermediate/mart counts. Keep GBFS observations distinct from the archive's historical trips. Document any official schema variants that do not fit existing aliases/contracts before broadening the loader.

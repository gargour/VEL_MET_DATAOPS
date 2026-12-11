# Mission 3–4 environment and test execution report

Mission 3 execution date: 2026-12-08; Mission 4 update: 2026-12-10; Mission 5 verification: 2026-12-11. Working branch: `feat/dataops-completion`. Python commands used `.venv\Scripts\python.exe` and corresponding `.venv\Scripts\*.exe` tools unless stated otherwise. In Mission 4/5, the user-designated DuckDB was intentionally opened and updated by authorized ingestion/build workflows; no database or Docker volume was deleted.

## Mission 5 final verification (2026-12-11)

| Check | Result |
|---|---|
| Current branch and worktree | `feat/dataops-completion`; all pre-existing modifications preserved; no commit, push, merge, or release |
| Existing historical trips | Raw, staging, intermediate, and mart: 1,484,733 rows and distinct `ride_id` each; 0 duplicates; both Raw/Mart `EXCEPT` checks return 0 |
| Historical ERA5 | 2,903 unique timestamps, 0 NULLs across required variables; 744/696/743/720 monthly hours; 23 local hours on 2024-03-10 |
| dbt host profile and worker profile | `dbt debug` passes on Windows and in the Prefect worker using the stable `vel_met` attached catalog |
| dbt freshness/build/docs | Freshness 2/2; full build 36/36 (13 models, 21 data tests, 2 unit tests; 0 WARN/ERROR/SKIP); docs generated; no full refresh |
| Python quality | Pytest 23 passed; Ruff passed; 5 JSON contracts passed; `pip check` clean |
| DVC/MinIO | With `.env` credentials loaded only into the local process, `dvc status -c` reports in sync; `dvc push` reports up to date; isolated `dvc pull` checksum matches `06d2e63f227ce218e0e6e084e2fd46f28ccfd2678b850c6738d9c1a722ce0538` |
| Evidence | `npm run build` passed in the service container; its dev server was restarted afterward and `/` returned HTTP 200 |
| Live Docker services | Prefect Server healthy, MinIO healthy, worker, exporter, Prometheus, Grafana, and Evidence Up; bootstrap and MinIO-init exited 0 as one-shot jobs |
| Prometheus/Grafana | Target `dataops` is UP; Grafana health is `ok`, Prometheus datasource/dashboard are provisioned; controlled failure alert remains firing within its 24-hour query window while the current failure counter is 0 |
| Gitleaks | v8.24.2 scanned project source folders, `.env.example`, and tracked working-tree changes with redaction; no leaks found |
| External CI and notifications | GitHub Actions was not triggered; no webhook is configured in the worker, so no external notification was sent |

The dbt profile now uses an in-memory connection with the existing DuckDB attached as `vel_met`. This prevents Windows and Docker from persisting view SQL with different catalog names. `scripts.backfill.trip_volume_report` also attaches the database read-only under that alias; its fixture test and the live database report both pass.

## Host and environment

| Command/check | Result | Notes |
|---|---|---|
| `python --version` / `.venv\Scripts\python.exe --version` | PASS | Python 3.11.9 |
| `.venv\Scripts\python.exe -m pip --version` | PASS | pip 24.0 |
| `.venv\Scripts\python.exe -m pip check` | PASS | `No broken requirements found.` |
| `py --list` | BLOCKED | `py` launcher is not installed/on PATH; `python` works |
| Package imports / versions | PASS | dlt 1.32.0, DuckDB 1.5.6, dbt-core 1.12.6, dbt-duckdb 1.11.1, Prefect 3.9.1, DVC 3.67.1, requests/jsonschema available |
| Pandera | PARTIAL | Not in requirements or imported; current contracts are row-level JSON Schema plus explicit checks. No dataframe-level Pandera checks exist. |
| `dlt --version` | PARTIAL | CLI probe did not complete: dlt's `is_folder_writable()` called `tempfile.NamedTemporaryFile` under the inaccessible Windows user-home context and stalled. `import dlt` reported 1.32.0 and real dlt pipelines ran after directing test context to a writable temporary directory. |
| `dbt --version`, `prefect version`, `dvc version` | PASS | dbt 1.12.6 + DuckDB adapter 1.11.1; Prefect 3.9.1; DVC 3.67.1 |
| Node/npm | PARTIAL | Node v22.22.3, npm 10.9.8; no `dashboard/node_modules`; `npm run build` reports `'evidence' is not recognized` |

### Network diagnosis

- `socket.getaddrinfo` resolved `pypi.org`, `capitalbikeshare.com`, `s3.amazonaws.com`, and `api.open-meteo.com`; DNS is not the observed failure.
- No HTTP(S) proxy environment variables or pip proxy config were found.
- TCP connection to port 443 for all four hostnames failed with `PermissionError [WinError 10013]`. This is consistent with a socket restriction. From this process, an OS firewall and execution-sandbox restriction cannot be distinguished. No firewall or security control was changed or bypassed.
- No Capital Bikeshare or Open-Meteo request/archive listing was attempted after confirming outbound TCP failure; archive metadata, sizes, and free space were therefore not measured in this run.

### Docker diagnosis

| Command/check | Result |
|---|---|
| `docker version` / `docker info` | Client 29.2.1 is installed; server request denied on `npipe:////./pipe/docker_engine` |
| `docker compose version` | v5.0.2 |
| Docker Desktop executable | Present |
| `Get-Service com.docker.service` | `Stopped`, startup type `Manual` |
| `docker compose config --quiet` | PASS; Docker CLI emitted denied `.docker/config.json` warnings |
| `docker compose ps` | BLOCKED; Docker Engine pipe access denied |
| `docker compose up --build -d` | Not run; Engine unavailable |

## Local quality and model checks

| Command | Result |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q` | **19 passed in 4.30s** (final run after timezone alignment) |
| `.venv\Scripts\ruff.exe check dlt_pipeline orchestration scripts tests` | All checks passed |
| `.venv\Scripts\python.exe scripts\validate_contracts.py` | Five JSON Schema files validated |
| `.venv\Scripts\python.exe -m compileall -q dlt_pipeline orchestration scripts tests` | Exit code 0 |
| `dbt debug --project-dir dbt_transform --profiles-dir dbt_transform` with temporary `DUCKDB_PATH` | All checks passed; connection OK |
| Default DuckDB path probe with `DUCKDB_PATH` unset and CWD `.tmp` | PASS | dlt `duckdb_path()` and dbt debug resolve to the same `.tmp/velos_meteo_pipeline.duckdb` file; this verifies the CWD-relative fallback while service configs use explicit `/data/vel_met.duckdb` |
| `python scripts/backfill.py --help` | PASS | Required date-bound CLI options are exposed; no archive download was triggered |
| `dbt ls ... --resource-type model` | 13 recognized models |
| `dbt ls ... --resource-type test` | 21 recognized data tests |
| `dbt ls ... --resource-type source` | 5 recognized sources |
| `dbt ls ... --resource-type unit_test` | 2 recognized unit tests |
| `dbt source freshness ...` | 2 sources passed on a recent temporary fixture |
| `dbt build ...` | 36/36 passed (13 models, 21 data tests, 2 unit tests); repeated with full fixtures, current-only sources, and the same temp DB after dlt ingestion |
| `dbt docs generate ...` | Catalog generated |
| Negative control: `dbt test --select no_negative_bike_availability` | Expected fail with 1 violating temporary row; fixture was recreated and build returned 36/36 |
| Three Evidence marts-only SQL queries | Executed on test marts; peak availability, daily weather/trips, and time-period trip rows returned |
| Prometheus exporter `collect()` | Executed against fixture DuckDB; exposed source row gauges, 0 quality failures, and freshness values (fixture ages 657s/524s); no HTTP scrape was performed |
| `git diff --check` | Exit code 0; Git printed only line-ending conversion notices |

`dbt ls` initially showed two deprecation warnings. They were fixed by moving usage flags from profiles to `dbt_project.yml`, nesting `accepted_values`/`relationships` arguments, and placing unit-test YAML under the dbt model path. Final parse/build emitted no deprecation warnings.

## Isolated dlt, DuckDB, and Prefect executions

- `pytest -q tests/test_dlt_runtime_idempotence.py`: 3 passed. Actual dlt 1.32.0 and DuckDB used mocked current-source JSON and a generated local ZIP, not mocked dlt.
- Current GBFS status, station information, and Open-Meteo each remained 1 row / 1 distinct key / 0 duplicates after exact replay. One invalid station record remained once in raw quarantine with rejection reason and stable ID.
- Historical trip fixture: first load 2 rows, second identical range skipped by manifest; final 2 distinct IDs, zero duplicates, archive/member and source lines retained.
- Historical weather fixture: repeated dlt merge left one row for one timestamp.
- dbt incremental trip fixture: repeated build left 1 row, 1 distinct ID, 0 duplicates. These are test-only synthetic rows.
- Actual mocked dlt and dbt both opened `data/mission3_dlt_idempotence.duckdb`; dbt built marts and tests successfully from the dlt raw tables.
- Prefect local flow was run with task bodies patched to controlled operations. Success called steps in order. A controlled ingest failure retried 3 times, then prevented dbt and publication; failure counter became 1. The test used `PREFECT_HOME` under `.tmp` because the host user-home SQLite path is not writable here. No daily deployment or webhook was registered/tested.

## DVC, CI, security, and services

| Check | Result |
|---|---|
| `dvc remote list` | `minio s3://vel-met-dataops-dvc/cache (default)` |
| `dvc status` | No data or pipelines tracked; command required a workspace-local `DVC_SITE_CACHE_DIR` due restricted default state-cache access |
| Sample inspection | 188-byte CSV is synthetic (`sample-001`, `sample-002`); DVC pointer was not retained and original CSV was not changed |
| `dvc push` / `dvc pull` | Not run; MinIO/Engine unavailable and no authentic sample tracked |
| Workflow YAML parse | PASS for CI, release, Prefect, Compose, Prometheus, and alert YAML |
| CI local equivalent commands | Ruff, pytest, contracts, and offline dbt fixture build passed |
| Gitleaks | BLOCKED; binary unavailable. Separate high-confidence scan found no AWS key IDs, private-key headers, GitHub tokens, or Slack tokens in tracked/non-ignored files |
| GitHub Actions / GHCR | Not run; no push, tag, or release |
| Prometheus/Grafana service, scrape, alert | BLOCKED; Engine unavailable |
| Evidence frontend build | BLOCKED; dependencies absent and `evidence` executable unavailable |

## Reproduction on an enabled host

```powershell
python -m pip check
dbt debug --project-dir dbt_transform --profiles-dir dbt_transform
dbt ls --project-dir dbt_transform --profiles-dir dbt_transform --resource-type model
dbt source freshness --project-dir dbt_transform --profiles-dir dbt_transform
dbt build --project-dir dbt_transform --profiles-dir dbt_transform
dbt docs generate --project-dir dbt_transform --profiles-dir dbt_transform
python scripts/backfill.py --start-date 2024-01-01 --end-date 2024-01-31
docker compose up --build -d
docker compose ps
docker compose logs
```

Run the date-bounded backfill a second time, record layer counts and distinct `ride_id`, and only scale after verifying archive sizes and disk. Do not use the fixture databases listed above to claim real data volume.

## Mission 4 — live database repair (2026-12-10)

All Mission 4 commands used the explicit path `DUCKDB_PATH=C:\Users\Asus\VEL_MET_DATAOPS\velos_meteo_pipeline.duckdb`.

| Command/action | Result |
|---|---|
| `python -m dlt_pipeline.ingestion` | Live authorized run succeeded: 879 GBFS station status, 879 station-information records, 1 current Open-Meteo record; zero GBFS rejects. |
| Read-only table inspection | All five required raw tables exist, including the January trips and historical weather tables. |
| Live Open-Meteo archive JSON comparison for 2024-01-01 | ERA5-Land: required arrays present but precipitation 0/24 and weather_code 0/24 non-null. ERA5: 24/24 non-null for both; hourly timestamps and temperature also present. |
| `python scripts/backfill.py --start-date 2024-01-01 --end-date 2024-01-31` | Exact trip replay returned `files=0, rows=0, skipped=1, raw_rows=0, rejected_rows=0`; weather replay merged 744 ERA5 rows. The corrected run's selected dbt build passed 15/15 with no skips and reported volumes. |
| `dbt source freshness --project-dir dbt_transform --profiles-dir dbt_transform` | **2/2 PASS** on current GBFS and Open-Meteo tables. |
| `dbt build --project-dir dbt_transform --profiles-dir dbt_transform` | **36/36 PASS**, 0 ERROR, 0 WARN, 0 SKIP; no `--full-refresh`. |
| `dbt docs generate --project-dir dbt_transform --profiles-dir dbt_transform` | Catalog generated at `dbt_transform/target/catalog.json`. |
| `.venv\Scripts\python.exe -m pytest -q` | **21 passed**. |
| `scripts/validate_contracts.py` | Five JSON Schema contracts validated. |
| Ruff and `git diff --check` | Passed. |

Post-run SQL results: Raw/staging/intermediate/mart each contain 238,834 trips, 238,834 distinct `ride_id`, and zero duplicates. The bidirectional Raw-vs-Mart ride-ID difference is zero. Historical weather has 744 distinct hours, 744 non-null temperature/precipitation/weather-code values, zero duplicate timestamps; `precipitation` is DOUBLE and `weather_code` BIGINT. The trip manifest still contains only the loaded January range and its original SHA-256.

The first corrected backfill-script attempt loaded/skipped its data steps but failed to find `dbt` on the Windows PATH. This was corrected by resolving `dbt.exe` next to the active Python executable. The final replay then completed successfully, including the backfill-only selector and volume report. No period beyond January 2024 was loaded. The one-million threshold remains unmet.

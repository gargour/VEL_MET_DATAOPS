# Initial repository audit

Audit date: 2026-12-08. Branch: `main`, HEAD `0c09b35` (`origin/main` locally). Worktree was clean before this audit. `git fetch origin` could not update `.git/FETCH_HEAD` (permission denied); remote freshness is therefore unverified. The workspace policy also prevents creating a branch in `.git`. No tracked data files or DuckDB database were found; `.gitignore` excludes `*.duckdb`.

| Exigence | État initial | Preuve | Action |
|---|---|---|---|
| Ingestion GBFS | Partielle | `dlt_pipeline/ingestion.py`: station_status only, append, no timeout or provenance | Harden requests; add station information and stable observation identity |
| Ingestion météo | Partielle | Current forecast only; no timeout, validation, or history | Harden and document limits |
| DuckDB | Partielle | dbt profile and dlt defaults use potentially different paths | Standardize `DUCKDB_PATH` |
| dbt Staging | Partielle | 2 SQL models | Normalize and cast |
| dbt Intermediate | Absente | No intermediate models | Add analysis-ready models |
| dbt Marts | Partielle | 3 models | Add facts and dimensions backed by available data |
| Tests génériques | Partielle | A few schema tests | Expand tests |
| Tests singuliers | Absents | No `tests/` SQL | Add business-rule tests |
| Tests unitaires dbt | Absents | No `unit_tests/` | Not implemented yet |
| Prefect | Absente | `orchestration/flows.py` is subprocess-only | Implement actual Prefect flow |
| Backfill | Absent | No backfill utility | Add partitioned public trip data loader |
| Retry | Absent | No retries configured | Add retries to orchestration |
| CI/CD | Partielle | `.github/workflows/ci.yml` runs ingestion and dbt only | Expand CI |
| DVC | Absent | No DVC configuration/files | Not implemented |
| Docker | Partielle | One pipeline service; no persistent database volume | Improve composition |
| Monitoring | Absent | No Prometheus/Grafana configuration | Not implemented |
| Data Contracts | Absents | No contract definitions | Not implemented |
| Dashboard | Absent | No BI configuration | Not implemented |
| Documentation | Partielle | README claims 10 tests passed without repository evidence | Correct documentation |
| Volume de données | Non mesuré | No local database/data artifact present | Load public historical trips and measure |

Tool availability: only Docker and pytest CLIs were found on PATH; `dlt`, `dbt`, `prefect`, and `dvc` are unavailable. No local DuckDB, parquet, CSV, or DVC files were found. `git log -10` shows active prior development; no history was removed. Runtime row counts and command results cannot be reported from this initial state.

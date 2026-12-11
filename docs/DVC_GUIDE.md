# DVC and MinIO

DVC 3.67.1 and the S3 plugin `dvc-s3` are pinned in `requirements-dev.txt`. The default remote is `minio`, configured as `s3://vel-met-dataops-dvc/cache` with the local endpoint `http://localhost:9000`. MinIO stores the DVC cache; the DuckDB warehouse and archive ZIPs are not tracked with DVC.

## Tracked sample

`data/reference/capital_bikeshare_daily_station_sample.csv` is an authentic, privacy-minimized aggregate from `main_marts.fct_trips`: 3,816 rows for 2024-01-01 through 2024-01-07, grouped by local date and start station. It contains no ride-level IDs. Its source archive, query, date range, row count and SHA-256 are recorded in `data/reference/capital_bikeshare_daily_station_sample.provenance.json`. The DVC pointer is `data/reference/capital_bikeshare_daily_station_sample.csv.dvc`.

The sample was pushed to MinIO and pulled into an isolated DVC cache. The restored file SHA-256 matched the source: `06d2e63f227ce218e0e6e084e2fd46f28ccfd2678b850c6738d9c1a722ce0538`. Current `dvc status -c` reports the local cache and MinIO remote in sync; `dvc push` reports that no upload is pending.

`data/reference/trips_sample.csv` is a separate 188-byte, two-row **synthetic QA fixture** (`sample-001`, `sample-002`). It is not DVC-tracked and must never be used for historical-volume claims.

## Credentials and verification

MinIO credentials belong in the ignored `.env` file and must be passed to DVC through process environment variables (`AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`). Do not add credentials to `.dvc/config`, print them, or place them in reports. This workspace has `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD` in its local environment file; map those values to the AWS variable names without echoing them.

With Docker Desktop running and the environment configured:

```powershell
dvc status
dvc status -c
dvc push
```

For a restore check, pull the `.dvc` pointer into a clean temporary DVC workspace, then compare the downloaded file SHA-256 with the provenance manifest. Do not overwrite or remove local source data to simulate a download.

The DVC pointer, sample, and provenance file are currently present in the worktree but have not been committed. No commit or push to Git was made.

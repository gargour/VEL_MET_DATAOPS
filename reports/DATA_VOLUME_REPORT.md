# Data volume and historical feasibility

Status at initial audit (2026-12-08): no DuckDB file or local dataset exists in the repository, and dlt/dbt are not installed on PATH. Consequently, raw, cleaned, mart, duplicate, and total row counts are **not measured**. The one-million-row requirement is not yet validated.

Capital Bikeshare publishes historical trip downloads freely. Its official system-data page says trip data files are published monthly, and the public S3 archive contains dated ZIP objects. This is real historical domain data, suitable for an incremental trip fact and partitioned backfill. GBFS station status remains a current-state feed and must not be described as historical. [Official system data](https://capitalbikeshare.com/system-data) · [Public archive index](https://s3.amazonaws.com/capitalbikeshare-data/index.html)

Reproducible volume verification after implementing/loading a historical-trip backfill:

```sql
SELECT COUNT(*) FROM raw_data.capital_bikeshare_trips;
SELECT COUNT(*) FROM marts.fct_trips;
SELECT COUNT(*) - COUNT(DISTINCT ride_id) AS duplicate_ride_ids FROM marts.fct_trips;
```

No claim of one million rows is made until these queries are executed against the resulting persistent database. Record downloaded periods, source object names, accepted/rejected records, and resulting counts here after a successful backfill.

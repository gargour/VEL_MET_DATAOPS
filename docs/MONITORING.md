# Monitoring

Prometheus scrapes the long-lived exporter at `http://localhost:8000/metrics`. Raw and published mart row counts, quarantine totals and current-source freshness come from DuckDB queries every 30 seconds. Duration, last success, and cumulative failures are written by the Prefect flow to `metrics_state.json`; the exporter reads dbt `run_results.json` to expose failed tests.

Grafana is at `http://localhost:3000` and provisions the DataOps overview dashboard. Prometheus is at `http://localhost:9090`. Rules flag flow failures and age thresholds: GBFS status older than 24 hours is stale; Open-Meteo current older than 12 hours is stale. These thresholds match the intended daily refresh cadence with buffer for provider/network delays.

Prometheus alert rules are evaluated locally. Discord/Slack notifications are currently sent by the Prefect failure hook when a webhook is configured; Prometheus Alertmanager delivery is not wired. Metrics and dashboard runtime were not verifiable without Docker/dependencies in the current workspace.

# ADR-005: BI integration status

## Context
The project must present marts through Metabase or Evidence while keeping a free local DuckDB stack.

## Decision
Use an Evidence SQL-as-code project with a DuckDB source pointing at the persistent database and source queries restricted to marts. Metabase's DuckDB connector is a community driver rather than an officially supported connector.

## Rationale
Avoid adding an unverified connector and claiming a live dashboard before it can read the configured marts.

## Alternatives
Metabase requires a community driver and additional plugin management; both tools require runtime validation against this repository's DuckDB file.

## Consequences
Dashboard files and a Compose service are present; the frontend build and runtime connection still require execution in a Docker-enabled environment.

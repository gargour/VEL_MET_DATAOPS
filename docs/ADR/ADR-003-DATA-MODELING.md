# ADR-003: dbt dimensional model

## Context
The assignment requires staging, intermediate, marts, dimensions, facts, incremental loads, and quality checks.

## Decision
Keep source-specific staging models; derive enriched status and trip intermediate models; publish station/time dimensions and station, trip, and weather facts.

## Rationale
The model layers separate source cleaning from analytical grain and avoid joining historical trips to GBFS UUIDs without a verified station mapping.

## Alternatives
One denormalized table was rejected because it obscures grain and makes independent status/trip histories difficult to test.

## Consequences
The historical trip source is the large fact candidate; dbt tests must confirm incrementality and schema behavior against the installed dbt-duckdb version.

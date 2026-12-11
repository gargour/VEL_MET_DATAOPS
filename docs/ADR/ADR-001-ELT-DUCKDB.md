# ADR-001: ELT in DuckDB

## Context
The required platform is a local/free analytical pipeline with a mandatory DuckDB baseline.

## Problem
Choose storage and transformation boundaries while preserving a simple reproducible setup.

## Decision
Load source data to DuckDB `raw_data` with dlt and transform in place through dbt staging, intermediate, and marts schemas.

## Rationale
This retains raw source payloads and uses the specified ELT tools without requiring cloud services.

## Alternatives
MinIO/Iceberg as the primary warehouse was rejected because it adds optional architecture and operational complexity. MinIO remains available for object artifacts.

## Consequences
DuckDB file locking requires a single writer at a time; persistent volumes and one worker are configured. Multi-writer scale-out is out of scope.

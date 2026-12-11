# ADR-002: Prefect 3 orchestration

## Context
The current orchestration was a plain subprocess script, while the project requires schedules, retries, and failure alerts.

## Problem
Choose an orchestrator that can run locally in Compose without a paid service.

## Decision
Use Prefect 3 server and process worker, with a daily America/New_York schedule, retry policies, and optional Discord/Slack failure hooks.

## Rationale
Prefect is already a project dependency and provides a local UI and deployment model.

## Alternatives
Airflow would add more services and setup; a custom scheduler would lack the required orchestration semantics.

## Consequences
The worker and server need persistent/configured deployment state; actual deployment remains to be runtime-tested.

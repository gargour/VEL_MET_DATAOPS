# ADR-004: Public historical trip data

## Context
Current GBFS status is not a historical archive, yet the assignment sets a one-million-row target.

## Decision
Use monthly public Capital Bikeshare trip archives, discovered from the public S3 bucket, with date-window backfill, file manifest, deterministic row IDs, source provenance, and merge loading.

## Rationale
The official System Data page states that downloadable trip data is published monthly and dates its dataset back to the 2010 launch.

## Alternatives
Synthetic snapshots and duplicated rows are prohibited; current GBFS snapshots cannot reconstruct uncollected past availability.

## Consequences
The data may contain sensitive mobility patterns and is subject to the publisher's license. No million-row claim is made until archives are fetched and SQL counts are recorded.

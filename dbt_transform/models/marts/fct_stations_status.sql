{{
    config(
        materialized='incremental',
        unique_key=['station_id', 'ingestion_run_id'],
        incremental_strategy='delete+insert'
    )
}}

select
    station_id,
    num_bikes_available,
    num_docks_available,
    is_installed,
    is_renting,
    is_returning,
    last_reported,
    observed_at,
    ingestion_run_id
from {{ ref('int_station_status_enriched') }}

{% if is_incremental() %}
    -- Cette condition s'exécute uniquement lors des exécutions incrémentielles (hors premier chargement complet)
    where observed_at >= coalesce((select max(observed_at) - interval '1 day' from {{ this }}), timestamptz '1900-01-01 00:00:00+00')
{% endif %}

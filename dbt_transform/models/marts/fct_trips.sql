{{ config(materialized='incremental', unique_key='ride_id', incremental_strategy='delete+insert') }}

select
    ride_id,
    started_at,
    ended_at,
    duration_seconds,
    start_station_id,
    start_station_name,
    end_station_id,
    end_station_name,
    member_type,
    source_file,
    source_line_number
from {{ ref('int_trip_enriched') }}
where ride_id is not null
{% if is_incremental() %}
  {% if var('backfill_start', none) and var('backfill_end', none) %}
  and started_at >= cast('{{ var("backfill_start") }}' as timestamp)
  and started_at < cast('{{ var("backfill_end") }}' as timestamp) + interval '1 day'
  {% else %}
  and started_at >= coalesce((select max(started_at) - interval '2 days' from {{ this }}), timestamp '1900-01-01')
  {% endif %}
{% endif %}

{% set station_status = source('raw_data', 'stations_gbfs') %}
{% if execute and load_relation(station_status) is none %}
select
    cast(null as varchar) as station_id,
    cast(null as integer) as num_bikes_available,
    cast(null as integer) as num_docks_available,
    cast(null as integer) as is_installed,
    cast(null as integer) as is_renting,
    cast(null as integer) as is_returning,
    cast(null as bigint) as last_reported,
    cast(null as timestamptz) as observed_at,
    cast(null as varchar) as ingestion_run_id
where false
{% else %}
select
    cast(station_id as varchar) as station_id,
    try_cast(num_bikes_available as integer) as num_bikes_available,
    try_cast(num_docks_available as integer) as num_docks_available,
    try_cast(is_installed as integer) as is_installed,
    try_cast(is_renting as integer) as is_renting,
    try_cast(is_returning as integer) as is_returning,
    try_cast(last_reported as bigint) as last_reported,
    try_cast(observed_at as timestamptz) as observed_at,
    cast(ingestion_run_id as varchar) as ingestion_run_id
from {{ station_status }}
where station_id is not null
{% endif %}

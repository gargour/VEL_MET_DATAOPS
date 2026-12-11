{% set station_info = source('raw_data', 'station_information') %}
{% if execute and load_relation(station_info) is none %}
select
    cast(null as varchar) as station_id,
    cast(null as varchar) as station_name,
    cast(null as double) as latitude,
    cast(null as double) as longitude,
    cast(null as integer) as capacity
where false
{% else %}
select
    cast(station_id as varchar) as station_id,
    nullif(trim(name), '') as station_name,
    try_cast(lat as double) as latitude,
    try_cast(lon as double) as longitude,
    try_cast(capacity as integer) as capacity
from {{ station_info }}
where station_id is not null
{% endif %}

{% set current_weather = source('raw_data', 'meteo_open_meteo') %}
{% if execute and load_relation(current_weather) is none %}
select
    cast(null as timestamp) as observation_time,
    cast(null as double) as temperature_2m,
    cast(null as double) as precipitation,
    cast(null as integer) as weather_code,
    cast(null as varchar) as ingestion_run_id
where false
{% else %}
select
    try_cast(time as timestamp) as observation_time,
    try_cast(temperature_2m as double) as temperature_2m,
    try_cast(precipitation as double) as precipitation,
    try_cast(weather_code as integer) as weather_code,
    ingestion_run_id
from {{ current_weather }}
{% endif %}

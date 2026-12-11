{% set trip_source = source('raw_data', 'capital_bikeshare_trips') %}
{% if execute and load_relation(trip_source) is none %}
select
    cast(null as varchar) as ride_id,
    cast(null as bigint) as duration_seconds,
    cast(null as timestamp) as started_at,
    cast(null as timestamp) as ended_at,
    cast(null as varchar) as start_station_id,
    cast(null as varchar) as start_station_name,
    cast(null as varchar) as end_station_id,
    cast(null as varchar) as end_station_name,
    cast(null as varchar) as member_type,
    cast(null as varchar) as source_file,
    cast(null as bigint) as source_line_number
where false
{% else %}
select
    cast(ride_id as varchar) as ride_id,
    try_cast(duration_seconds as bigint) as duration_seconds,
    case
        -- Capital Bikeshare CSV timestamps are local, timezone-naive wall times.
        -- dlt may persist those values as TIMESTAMPTZ in the host timezone; recover
        -- the original naive value from its UTC instant before date filtering.
        when typeof(started_at) = 'TIMESTAMP WITH TIME ZONE'
            then cast(strftime(started_at at time zone 'UTC', '%Y-%m-%d %H:%M:%S.%f') as timestamp)
        else try_cast(started_at as timestamp)
    end as started_at,
    try_cast(ended_at as timestamp) as ended_at,
    nullif(trim(start_station_id), '') as start_station_id,
    nullif(trim(start_station_name), '') as start_station_name,
    nullif(trim(end_station_id), '') as end_station_id,
    nullif(trim(end_station_name), '') as end_station_name,
    nullif(trim(member_type), '') as member_type,
    source_file,
    try_cast(source_line_number as bigint) as source_line_number
from {{ trip_source }}
where started_at is not null
{% endif %}

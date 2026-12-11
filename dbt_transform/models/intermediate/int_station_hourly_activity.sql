select
    station_id,
    date_trunc('hour', observed_at) as observation_hour,
    avg(try_cast(num_bikes_available as double)) as avg_bikes_available,
    avg(try_cast(num_docks_available as double)) as avg_docks_available,
    count(*) as observation_count
from {{ ref('int_station_status_enriched') }}
where observed_at is not null
group by 1, 2

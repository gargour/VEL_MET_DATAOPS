select
    s.station_id,
    i.station_name,
    i.latitude,
    i.longitude,
    s.num_bikes_available,
    s.num_docks_available,
    s.is_installed,
    s.is_renting,
    s.is_returning,
    try_cast(s.last_reported as bigint) as last_reported,
    try_cast(s.observed_at as timestamptz) as observed_at,
    s.ingestion_run_id
from {{ ref('stg_stations') }} s
left join {{ ref('stg_station_information') }} i using (station_id)

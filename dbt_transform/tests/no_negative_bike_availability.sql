select station_id, observed_at, num_bikes_available
from {{ ref('stg_stations') }}
where try_cast(num_bikes_available as integer) < 0

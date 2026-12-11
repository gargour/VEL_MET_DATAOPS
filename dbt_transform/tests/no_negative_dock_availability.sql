select station_id, observed_at, num_docks_available
from {{ ref('stg_stations') }}
where try_cast(num_docks_available as integer) < 0

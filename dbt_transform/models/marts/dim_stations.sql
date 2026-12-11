{{
    config(
        materialized='table'
    )
}}

select station_id, station_name, latitude, longitude, capacity
from {{ ref('stg_station_information') }}
where station_id is not null
qualify row_number() over (partition by station_id order by station_name) = 1

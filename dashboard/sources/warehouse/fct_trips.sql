select cast(started_at as date) as trip_date,
       extract(hour from started_at)::integer as trip_hour,
       start_station_id,
       start_station_name,
       count(*) as trip_count
from main_marts.fct_trips
group by 1, 2, 3, 4

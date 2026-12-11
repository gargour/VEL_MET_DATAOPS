# Capital Bikeshare: trips, weather, and station availability

All queries below read dbt marts. Weather values come from the ERA5 reanalysis and should be interpreted as regional reanalysis data, not direct station measurements. The charts describe associations and do not claim that weather causes trip changes. Station status is a live GBFS snapshot; it is not a historical availability series.

## Which stations have low availability during commute peaks?

The current status mart contains one observation per station and run. The table reports bikes available as a share of known station capacity and flags stations with fewer than 20% of docks usable for departures. Since this feed is current, it cannot establish historical peak-hour availability.

```sql peak_availability
select d.station_id,
       d.station_name,
       s.observed_at,
       s.num_bikes_available,
       s.num_docks_available,
       d.capacity,
       round(100.0 * s.num_bikes_available / nullif(d.capacity, 0), 1) as bike_capacity_pct,
       case when extract(hour from s.observed_at at time zone 'America/New_York') between 7 and 9
                  or extract(hour from s.observed_at at time zone 'America/New_York') between 16 and 18
            then 'Peak-hour snapshot' else 'Outside peak hours' end as observation_period,
       case when 100.0 * s.num_bikes_available / nullif(d.capacity, 0) < 20
            then 'Low bike availability' else 'Available' end as availability_status
from warehouse.fct_stations_status s
join warehouse.dim_stations d using (station_id)
qualify row_number() over (partition by s.station_id order by s.observed_at desc) = 1
order by bike_capacity_pct nulls first, d.station_name
```

<DataTable data={peak_availability} />

## How are weather, trips, and bike availability associated?

Daily trip counts are aligned to local calendar days and joined to ERA5 reanalysis. The second table shows the current GBFS availability snapshot by station. Historical availability cannot be joined to the archived weather period because this project does not yet retain historical GBFS snapshots.

```sql daily_weather_trips
with trips_by_day as (
    select trip_date, sum(trip_count) as trips
    from warehouse.fct_trips
    group by 1
), weather_by_day as (
    select cast(observation_time at time zone 'America/New_York' as date) as trip_date,
           avg(temperature) as temperature_c,
           sum(precipitation) as precipitation_mm,
           count(*) as weather_hours
    from warehouse.fct_meteo
    group by 1
)
select t.trip_date, t.trips, w.temperature_c, w.precipitation_mm, w.weather_hours
from trips_by_day t
left join weather_by_day w using (trip_date)
order by t.trip_date
```

<LineChart data={daily_weather_trips} x=trip_date y=trips />
<DataTable data={daily_weather_trips} />

```sql current_station_availability
select d.station_name, s.observed_at,
       s.num_bikes_available, s.num_docks_available, d.capacity,
       round(100.0 * s.num_bikes_available / nullif(d.capacity, 0), 1) as bike_capacity_pct
from warehouse.fct_stations_status s
join warehouse.dim_stations d using (station_id)
qualify row_number() over (partition by s.station_id order by s.observed_at desc) = 1
order by bike_capacity_pct nulls first, d.station_name
```

<DataTable data={current_station_availability} />

## How do trips and availability evolve by station, day, and period?

Trips are grouped by local start date, start station, and `dim_datetime` period. Availability is shown as a separate latest snapshot by station because `fct_stations_status` does not contain historical date coverage.

```sql trips_by_station_period
select d.date_key,
       t.start_station_id as station_id,
       coalesce(s.station_name, t.start_station_name, 'Unknown station') as station_name,
       d.time_period,
       sum(t.trip_count) as trips
from warehouse.fct_trips t
join warehouse.dim_datetime d
  on t.trip_date = d.date_key
 and t.trip_hour = d.hour
left join warehouse.dim_stations s on t.start_station_id = s.station_id
group by 1, 2, 3, 4
order by 1, 3, 4
```

<LineChart data={trips_by_station_period} x=date_key y=trips series=time_period />
<DataTable data={trips_by_station_period} />

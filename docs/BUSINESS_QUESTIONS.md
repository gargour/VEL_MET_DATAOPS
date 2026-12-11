# Questions métier

Le dashboard Evidence est dans `dashboard/` et interroge uniquement les marts dbt via `dashboard/sources/warehouse`. Les timestamps de trajets sont conservés dans l'heure locale du fichier source; ne les interprétez pas comme UTC sans conversion documentée.

## 1. Stations à faible disponibilité aux heures de pointe

```sql
select station_id, date_trunc('hour', observed_at) as hour,
       avg(num_bikes_available) as mean_bikes,
       avg(num_docks_available) as mean_open_docks,
       count(*) filter (where num_bikes_available = 0) as empty_observations
from main_marts.fct_stations_status
where extract(hour from observed_at) between 7 and 9
   or extract(hour from observed_at) between 16 and 18
group by 1, 2 order by 2, 3;
```

## 2. Météo et volume de trajets observés

```sql
with trips_by_day as (
    select cast(started_at as date) as trip_date, count(*) as trips
    from main_marts.fct_trips
    group by 1
), weather_by_day as (
    select cast(observation_time as date) as trip_date,
           avg(temperature) as temperature_c,
           sum(precipitation) as precipitation_mm
    from main_marts.fct_meteo
    group by 1
)
select t.trip_date, t.trips, w.temperature_c, w.precipitation_mm
from trips_by_day t
left join weather_by_day w using (trip_date)
order by t.trip_date;
```

Il s'agit d'une association descriptive, pas d'une causalité. Le flux météo courant ne couvre pas les périodes historiques des trajets; il faut charger une source historique météo avant d'interpréter ces comparaisons rétrospectives.

## 3. Trajets par jour et période

```sql
select d.date_key, d.time_period, count(*) as trips
from main_marts.fct_trips t
join main_marts.dim_datetime d
  on cast(t.started_at as date) = d.date_key
 and extract(hour from t.started_at) = d.hour
group by 1, 2 order by 1, 2;
```

Filtres suggérés : plage de dates, station et période. Les codes station historiques ne correspondent pas nécessairement aux UUID GBFS; ne faites pas cette jointure sans table de correspondance vérifiée.

Trip and hourly weather timestamps use America/New_York for business-time joins. Daily weather is aggregated before joining to trip counts so precipitation is not multiplied by the number of rides.

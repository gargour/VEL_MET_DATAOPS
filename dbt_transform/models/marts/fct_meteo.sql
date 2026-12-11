{{
    config(
        materialized='table'
    )
}}

select observation_time, temperature, precipitation, weather_code, weather_source, weather_model
from (
    select observation_time, temperature_2m as temperature, precipitation, weather_code,
           'current_api' as weather_source, null::varchar as weather_model
    from {{ ref('stg_meteo') }}
    where observation_time is not null
    union all
    select observation_time, temperature_2m as temperature, precipitation, weather_code,
           'historical_reanalysis' as weather_source, weather_model
    from {{ ref('stg_historical_meteo') }}
    where observation_time is not null
) observations
qualify row_number() over (
    partition by observation_time
    order by case when weather_source = 'current_api' then 0 else 1 end
) = 1

{% set historical_weather = source('raw_data', 'historical_weather') %}
{% if execute and load_relation(historical_weather) is none %}
select
    cast(null as timestamp) as observation_time,
    cast(null as double) as temperature_2m,
    cast(null as double) as precipitation,
    cast(null as integer) as weather_code,
    cast(null as varchar) as weather_model
where false
{% else %}
{% set columns = adapter.get_columns_in_relation(historical_weather) | map(attribute='name') | map('lower') | list %}
select
    case
        -- Keep DST-correct instants when dlt stores timezone-aware API values.
        -- Offline fixtures contain naive America/New_York wall times instead.
        when typeof(hw.time) = 'TIMESTAMP WITH TIME ZONE'
            then cast(hw.time as timestamptz)
        else try_cast(hw.time as timestamp) at time zone 'America/New_York'
    end as observation_time,
    try_cast(hw.temperature_2m as double) as temperature_2m,
    {% if 'precipitation' in columns %}try_cast(hw.precipitation as double){% else %}cast(null as double){% endif %} as precipitation,
    {% if 'weather_code' in columns %}try_cast(hw.weather_code as integer){% else %}cast(null as integer){% endif %} as weather_code,
    {% if 'model' in columns %}cast(hw.model as varchar){% else %}cast(null as varchar){% endif %} as weather_model
from {{ historical_weather }} as hw
where hw.time is not null
{% endif %}

select distinct
    cast(started_at as date) as date_key,
    cast(started_at as date) as date,
    extract(hour from started_at)::integer as hour,
    extract(day from started_at)::integer as day,
    extract(month from started_at)::integer as month,
    extract(year from started_at)::integer as year,
    extract(isodow from started_at)::integer as weekday,
    case when extract(hour from started_at) between 7 and 9 or extract(hour from started_at) between 16 and 18 then 'peak'
         when extract(hour from started_at) between 6 and 21 then 'daytime' else 'night' end as time_period
from {{ ref('stg_trips') }}
where started_at is not null

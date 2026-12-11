select
    t.*,
    cast(t.started_at as date) as trip_date,
    extract(hour from t.started_at) as trip_hour,
    case when extract(hour from t.started_at) between 7 and 9 or extract(hour from t.started_at) between 16 and 18 then true else false end as is_peak_hour
from {{ ref('stg_trips') }} t

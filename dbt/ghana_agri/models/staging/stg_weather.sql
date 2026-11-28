select
    payload:region::string                              as region,
    d.value::date                                       as obs_date,
    payload:daily:temperature_2m_max[d.index]::float    as temp_max_c,
    payload:daily:temperature_2m_min[d.index]::float    as temp_min_c,
    payload:daily:precipitation_sum[d.index]::float     as rainfall_mm,
    src_file,
    loaded_at
from {{ source('raw', 'raw_weather') }},
    lateral flatten(input => payload:daily:time) d
qualify row_number() over (
    partition by region, obs_date
    order by loaded_at desc
) = 1
with daily as (
    select
        region,
        year(obs_date) as year,
        temp_max_c,
        temp_min_c,
        rainfall_mm
    from {{ ref('stg_weather') }}
),

regional_year as (
    select
        region,
        year,
        avg(temp_max_c)   as avg_temp_max_c,
        avg(temp_min_c)   as avg_temp_min_c,
        sum(rainfall_mm)  as total_rainfall_mm
    from daily
    group by region, year
    having count(*) >= 365   -- only complete years
)

select
    year,
    count(distinct region)       as regions_covered,
    avg(avg_temp_max_c)          as avg_temp_max_c,
    avg(avg_temp_min_c)          as avg_temp_min_c,
    avg(total_rainfall_mm)       as avg_rainfall_mm
from regional_year
group by year
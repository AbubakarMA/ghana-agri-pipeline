with crops as (
    select
        item,
        year,
        max(case when element = 'Yield'          then value end) as yield_per_ha,
        max(case when element = 'Yield'          then unit  end) as yield_unit,
        max(case when element = 'Area harvested' then value end) as area_harvested_ha,
        max(case when element = 'Production'     then value end) as production_t
    from {{ ref('stg_crops') }}
    where element in ('Yield', 'Area harvested', 'Production')
    group by item, year
)

select
    c.item,
    c.year,
    c.yield_per_ha,
    c.yield_unit,
    c.area_harvested_ha,
    c.production_t,
    w.avg_temp_max_c,
    w.avg_temp_min_c,
    w.avg_rainfall_mm
from crops c
inner join {{ ref('mart_weather_yearly') }} w
    on c.year = w.year
where c.yield_per_ha is not null
  and c.yield_unit like '%/ha'
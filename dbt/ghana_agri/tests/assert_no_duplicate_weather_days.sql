select region, obs_date, count(*) as n
from {{ ref('stg_weather') }}
group by region, obs_date
having count(*) > 1
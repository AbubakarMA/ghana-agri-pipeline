select *
from {{ ref('stg_weather') }}
where rainfall_mm < 0
   or temp_max_c < temp_min_c
   or temp_max_c not between 10 and 50
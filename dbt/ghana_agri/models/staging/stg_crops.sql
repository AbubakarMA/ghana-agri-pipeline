select
    area_code::int         as area_code,
    area,
    item_code::int         as item_code,
    item,
    element_code::int      as element_code,
    element,
    year::int              as year,
    unit,
    try_to_double(value)   as value,
    flag
from {{ source('raw', 'raw_crops') }}
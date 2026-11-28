# Data dictionary

## Sources

- Weather: Open-Meteo historical archive, daily values for six Ghana locations
  (Accra, Kumasi, Tamale, Techiman, Wa, Ho), 1990 to present.
- Crops: FAOSTAT "Crops and livestock products", Ghana, 1961-2024.

## mart_weather_yearly

One row per year, 1990-2024. Only complete years (at least 365 daily values per
location) are included. Values are averages across the six locations, not a
national measurement.

- avg_temp_max_c: yearly mean of daily maximum temperature, in degrees Celsius.
- avg_temp_min_c: yearly mean of daily minimum temperature, in degrees Celsius.
- avg_rainfall_mm: yearly total rainfall in millimetres, averaged across locations.
- regions_covered: number of locations that contributed to the year.

## mart_yield_weather

One row per crop per year (1990-2024), joining crop statistics to yearly weather.

- item: crop name as published by FAOSTAT (for example "Maize (corn)").
- yield_per_ha: harvested production per hectare, in kg/ha.
- area_harvested_ha: land area harvested, in hectares.
- production_t: total production, in tonnes.
- The weather columns are the same as in mart_weather_yearly for that year.

## Caveats

- Yields rise over time because of better seeds and farming methods, so raw
  correlations with weather can be misleading.
- Weather is an average of six locations, not the specific growing areas.
- The dataset has about 35 years, so relationships are descriptive, not causal.

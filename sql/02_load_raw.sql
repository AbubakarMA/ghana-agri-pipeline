-- Raw layer: tables and loads from the S3 stage.
-- COPY INTO remembers which files it has loaded, so re-running is safe.
-- Do not use FORCE = TRUE unless you truncate the table first, or rows are duplicated.
USE ROLE SYSADMIN;
USE WAREHOUSE agri_wh;
USE SCHEMA ghana_agri.raw;

-- Weather: each JSON file is kept whole as one VARIANT value
CREATE TABLE IF NOT EXISTS raw_weather (
  src_file  STRING,
  loaded_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
  payload   VARIANT
);

COPY INTO raw_weather (src_file, payload)
FROM (
  SELECT METADATA$FILENAME, $1
  FROM @s3_raw_stage/weather/
)
FILE_FORMAT = (FORMAT_NAME = json_ff);

-- Crops: everything as text, exactly as published
CREATE TABLE IF NOT EXISTS raw_crops (
  area_code      STRING,
  area_code_m49  STRING,
  area           STRING,
  item_code      STRING,
  item_code_cpc  STRING,
  item           STRING,
  element_code   STRING,
  element        STRING,
  year_code      STRING,
  year           STRING,
  unit           STRING,
  value          STRING,
  flag           STRING,
  note           STRING,
  src_file       STRING,
  loaded_at      TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

COPY INTO raw_crops (
  area_code, area_code_m49, area, item_code, item_code_cpc, item,
  element_code, element, year_code, year, unit, value, flag, note, src_file
)
FROM (
  SELECT $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14, METADATA$FILENAME
  FROM @s3_raw_stage/crops/
)
FILE_FORMAT = (FORMAT_NAME = csv_ff);

-- Checks
SELECT src_file, COUNT(*) AS times_loaded FROM raw_weather GROUP BY src_file ORDER BY src_file;
SELECT COUNT(*) AS crop_rows FROM raw_crops;

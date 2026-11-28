-- Snowflake setup for ghana-agri-pipeline.
-- Replace every <placeholder> with your own value. Never commit real keys.
USE ROLE SYSADMIN;

CREATE WAREHOUSE IF NOT EXISTS agri_wh
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE;

CREATE DATABASE IF NOT EXISTS ghana_agri;
CREATE SCHEMA IF NOT EXISTS ghana_agri.raw;
CREATE SCHEMA IF NOT EXISTS ghana_agri.analytics;

USE WAREHOUSE agri_wh;
USE SCHEMA ghana_agri.raw;

CREATE FILE FORMAT IF NOT EXISTS json_ff TYPE = 'JSON';

CREATE FILE FORMAT IF NOT EXISTS csv_ff
  TYPE = 'CSV'
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = '"'
  NULL_IF = ('');

-- External stage on the S3 bucket. The keys belong to an IAM user whose policy
-- only allows access to this one bucket.
CREATE STAGE IF NOT EXISTS s3_raw_stage
  URL = 's3://<your-bucket-name>/raw/'
  CREDENTIALS = (AWS_KEY_ID = '<aws access key id>' AWS_SECRET_KEY = '<aws secret access key>');

LIST @s3_raw_stage;

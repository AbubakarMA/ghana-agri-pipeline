import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import snowflake.connector
from dagster import (
    AssetExecutionContext,
    AssetSelection,
    Definitions,
    RetryPolicy,
    ScheduleDefinition,
    asset,
    define_asset_job,
)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ingestion import weather_to_s3 

DBT_DIR = ROOT / "dbt" / "ghana_agri"
DBT_EXE = ROOT / ".venv-dbt" / "Scripts" / "dbt.exe"


@asset(
    group_name="ingestion",
    retry_policy=RetryPolicy(max_retries=2, delay=60),
)
def weather_raw(context: AssetExecutionContext) -> None:
    """Pull the latest 30 days of Open-Meteo weather into S3."""
    end = date.today() - timedelta(days=3)  
    start = end - timedelta(days=29)
    context.log.info(f"Ingesting weather {start} to {end}")
    weather_to_s3.main(start.isoformat(), end.isoformat())


def sf_connect():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role="SYSADMIN",
        warehouse="AGRI_WH",
        database="GHANA_AGRI",
        schema="RAW",
    )


@asset(group_name="loading", deps=[weather_raw])
def weather_snowflake(context: AssetExecutionContext) -> None:
    """Load any new weather files from S3 into raw_weather."""
    conn = sf_connect()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            COPY INTO raw_weather (src_file, payload)
            FROM (SELECT METADATA$FILENAME, $1 FROM @s3_raw_stage/weather/)
            FILE_FORMAT = (FORMAT_NAME = json_ff)
            """
        )
        context.log.info(f"COPY result: {cur.fetchall()}")
    finally:
        conn.close()


@asset(group_name="transform", deps=[weather_snowflake])
def dbt_models(context: AssetExecutionContext) -> None:
    """Run dbt build (models plus tests) in its own environment."""
    result = subprocess.run(
        [str(DBT_EXE), "build", "--project-dir", str(DBT_DIR)],
        capture_output=True,
        text=True,
    )
    context.log.info(result.stdout[-3000:])
    if result.returncode != 0:
        context.log.error(result.stderr[-3000:])
        raise Exception("dbt build failed, see the log above")


daily_job = define_asset_job(
    "daily_weather_pipeline",
    selection=AssetSelection.all(),
)

daily_schedule = ScheduleDefinition(
    job=daily_job,
    cron_schedule="0 6 * * *",
    execution_timezone="Africa/Accra",
)

defs = Definitions(
    assets=[weather_raw, weather_snowflake, dbt_models],
    jobs=[daily_job],
    schedules=[daily_schedule],
)
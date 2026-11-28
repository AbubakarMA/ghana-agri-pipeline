import os

import snowflake.connector
from dotenv import load_dotenv

load_dotenv()

conn = snowflake.connector.connect(
    account=os.environ["SNOWFLAKE_ACCOUNT"],
    user=os.environ["ASSISTANT_SNOWFLAKE_USER"],
    private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
    role="ASSISTANT_RO",
    warehouse="AGRI_WH",
    database="GHANA_AGRI",
    schema="ANALYTICS",
)
cur = conn.cursor()
cur.execute(
    "select year, yield_per_ha from mart_yield_weather "
    "where item ilike '%maize%' order by yield_per_ha desc limit 3"
)
print(cur.fetchall())
conn.close()
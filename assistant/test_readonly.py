import sys

sys.path.insert(0, "assistant")
from ask import snowflake_conn

conn = snowflake_conn()
cur = conn.cursor()
try:
    cur.execute("DROP TABLE mart_yield_weather")
    print("PROBLEM: the drop worked")
except Exception as e:
    print("Good, blocked:", str(e)[:120])
finally:
    conn.close()
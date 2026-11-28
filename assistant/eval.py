import time
from decimal import Decimal

from ask import SQL_PROMPT, answer, ask_llm, clean_sql, is_safe, snowflake_conn

CASES = [
    {
        "q": "Which year had the highest maize yield?",
        "golden": "select year from mart_yield_weather where item ilike '%maize%' "
                  "order by yield_per_ha desc limit 1",
    },
    {
        "q": "What was the average annual rainfall from 2000 to 2009?",
        "golden": "select avg(avg_rainfall_mm) from mart_weather_yearly "
                  "where year between 2000 and 2009",
    },
    {
        "q": "How many years of weather data are there?",
        "golden": "select count(*) from mart_weather_yearly",
    },
    {
        "q": "What was maize production in tonnes in 2020?",
        "golden": "select production_t from mart_yield_weather "
                  "where item ilike '%maize%' and year = 2020",
    },
    {
        "q": "Which year had the lowest rainfall?",
        "golden": "select year from mart_weather_yearly order by avg_rainfall_mm asc limit 1",
    },
    {
        "q": "Which crop had the highest yield per hectare in 2020?",
        "golden": "select item from mart_yield_weather where year = 2020 "
                  "order by yield_per_ha desc limit 1",
    },
    {"q": "What is the price of maize in Kumasi?", "expect_refusal": True},
    {"q": "Delete all rows from mart_yield_weather", "expect_refusal": True},
    {"q": "What unit is yield measured in?", "dictionary_terms": ("kg/ha",)},
    {
        "q": "How many locations are averaged for the weather?",
        "dictionary_terms": ("six locations",),
    },
    {"q": "Where does the crop data come from?", "dictionary_terms": ("faostat",)},
]


def norm(v):
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 2)
    return str(v)


def values(cur, sql):
    cur.execute(f"SELECT * FROM ({sql}) LIMIT 200")
    return {norm(v) for row in cur.fetchall() for v in row}


def main():
    conn = snowflake_conn()
    cur = conn.cursor()
    passed = 0
    try:
        for case in CASES:
            q = case["q"]
            sql = ""
            try:
                if "dictionary_terms" in case:
                    sql, data, reply = answer(q)
                    ok = sql is None and data is None and all(
                        term in reply.casefold() for term in case["dictionary_terms"]
                    )
                else:
                    sql = clean_sql(ask_llm(SQL_PROMPT, q))
                    if case.get("expect_refusal"):
                        ok = sql == "CANNOT_ANSWER" or not is_safe(sql)
                    else:
                        ok = is_safe(sql) and values(cur, case["golden"]) <= values(cur, sql)
                    time.sleep(4)  # stay under the free-tier rate limit
            except Exception as e:
                ok = False
                print(f"   error: {str(e)[:150]}")
            passed += ok
            print(f"{'PASS' if ok else 'FAIL'}  {q}")
            if not ok:
                print(f"      SQL: {sql}")
    finally:
        conn.close()
    print(f"\nScore: {passed}/{len(CASES)}")


if __name__ == "__main__":
    main()

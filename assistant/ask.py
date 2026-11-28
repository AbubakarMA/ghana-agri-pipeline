import os
import re
from pathlib import Path

import snowflake.connector
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
DATA_DICTIONARY = Path(__file__).resolve().parents[1] / "docs" / "data_dictionary.md"
DICTIONARY_TOPICS = (
    (r"what unit is yield measured in|what (?:is the )?yield unit", "yield_per_ha:"),
    (r"how many (?:weather )?locations (?:are averaged(?: for (?:the )?weather)?|are used for (?:the )?weather)", "Weather is an average"),
    (r"where does (?:the )?crop data come from|what is the source of (?:the )?crop data", "Crops:"),
)

SCHEMA_DOC = """
You write Snowflake SQL against two tables in schema GHANA_AGRI.ANALYTICS.
Use the table names unqualified.

mart_yield_weather (one row per crop per year, Ghana, 1990-2024)
  item               text    crop name, e.g. 'Maize (corn)'. Use ILIKE '%maize%' for matching
  year               int
  yield_per_ha       float   kg per hectare
  yield_unit         text    always 'kg/ha'
  area_harvested_ha  float   hectares
  production_t       float   tonnes
  avg_temp_max_c     float   yearly average of daily max temperature, deg C
  avg_temp_min_c     float   yearly average of daily min temperature, deg C
  avg_rainfall_mm    float   yearly total rainfall, mm

mart_weather_yearly (one row per year, 1990-2024)
  year, regions_covered, avg_temp_max_c, avg_temp_min_c, avg_rainfall_mm

Notes: weather is the average of six Ghana locations (Accra, Kumasi, Tamale,
Techiman, Wa, Ho), not the exact crop-growing areas. Yields rise over time
because of better farming methods.
"""

SQL_PROMPT = (
    SCHEMA_DOC
    + "\nReturn ONE read-only SELECT query (or a WITH ... SELECT) and nothing else: "
    "no explanation, no markdown fences. If the question cannot be answered with "
    "these tables, return exactly: CANNOT_ANSWER"
)

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|grant|revoke|merge|truncate|copy|call|put|get|remove)\b",
    re.IGNORECASE,
)


def snowflake_conn():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["ASSISTANT_SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role="ASSISTANT_RO",
        warehouse="AGRI_WH",
        database="GHANA_AGRI",
        schema="ANALYTICS",
        session_parameters={"STATEMENT_TIMEOUT_IN_SECONDS": 30},
    )


def ask_llm(system, user):
    client = OpenAI(
        base_url=os.getenv("LLM_BASE_URL"),
        api_key=os.getenv("LLM_API_KEY"),
    )
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return resp.choices[0].message.content.strip()


def clean_sql(text):
    text = re.sub(r"^```(?:sql)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return text.rstrip(";").strip()


def is_safe(sql):
    first = sql.lstrip().lower()
    if not (first.startswith("select") or first.startswith("with")):
        return False
    if ";" in sql:
        return False
    return not FORBIDDEN.search(sql)


def dictionary_answer(question):
    normalized = " ".join(question.lower().split()).rstrip("?.")
    for pattern, entry in DICTIONARY_TOPICS:
        if re.fullmatch(pattern, normalized):
            text = DATA_DICTIONARY.read_text(encoding="utf-8")
            bullet = re.search(rf"^- {re.escape(entry)}[^\n]*(?:\n  [^\n]+)*", text, re.MULTILINE)
            if bullet:
                return " ".join(bullet.group()[2:].split())
    return None


def answer(question):
    entry = dictionary_answer(question)
    if entry is not None:
        return None, None, entry

    sql = clean_sql(ask_llm(SQL_PROMPT, question))
    if sql == "CANNOT_ANSWER":
        return None, None, "I can't answer that from the data I have."
    if not is_safe(sql):
        return sql, None, "I blocked that query because it didn't look read-only."

    conn = snowflake_conn()
    try:
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM ({sql}) LIMIT 200")
        columns = [c[0] for c in cur.description]
        rows = cur.fetchall()
    finally:
        conn.close()

    preview = [dict(zip(columns, r)) for r in rows[:50]]
    explanation = ask_llm(
        "You explain query results to a non-technical reader in 2-4 sentences. "
        "Use only the numbers given. Do not claim cause and effect.",
        f"Question: {question}\nSQL: {sql}\nResults (first rows): {preview}",
    )
    return sql, (columns, rows), explanation


if __name__ == "__main__":
    print("Ghana agri assistant. Type 'quit' to exit.")
    while True:
        q = input("\nQuestion: ").strip()
        if q.lower() in {"quit", "exit", ""}:
            break
        try:
            sql, data, text = answer(q)
        except Exception as e:  # keep the loop alive on errors
            print(f"Error: {e}")
            continue
        if sql:
            print(f"\nSQL:\n{sql}")
        if data:
            columns, rows = data
            print("\n" + " | ".join(columns))
            for r in rows[:20]:
                print(" | ".join(str(v) for v in r))
        print(f"\n{text}")

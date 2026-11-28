# Ghana Agri Pipeline

An end-to-end data engineering project. Weather and crop data for Ghana flow from
public sources into S3 and Snowflake, are modeled with dbt, run on a schedule with
Dagster, and can be queried in plain English by a text-to-SQL assistant that is
tested against known answers.

## Architecture

![Dagster asset graph](docs/dagster_assets.png)
![Assistant answering questions](docs/assistant_demo.png)

```mermaid
flowchart LR
    A[Open-Meteo API] --> C[Python ingestion]
    B[FAOSTAT CSV] --> C
    C --> D[(S3 raw bucket)]
    D --> E[Snowflake RAW schema]
    E --> F[dbt staging views]
    F --> G[dbt marts]
    G --> H[Text-to-SQL assistant]
    I[Dagster] -. schedules .-> C
    I -. runs .-> E
    I -. runs .-> F
```

## What it does

- Pulls daily weather (max/min temperature, rainfall) for six Ghana locations
  (Accra, Kumasi, Tamale, Techiman, Wa, Ho) from 1990 to today, about 77,000 rows
- Answers questions about definitions and caveats from a data dictionary (keyword retrieval, no embeddings).
- Loads FAOSTAT crop production data for Ghana, 1961 to 2024, about 15,700 rows
- Lands raw files unchanged in S3, then loads them into Snowflake
- Builds staging views and two mart tables with dbt: yearly weather, and crop yield
  joined to weather. Models are covered by data tests.
- Runs ingestion, load and dbt in order with Dagster, with retries and a daily schedule
- Lets a user ask questions such as "Which year had the highest maize yield?", turns
  them into read-only SQL, runs the query and explains the result

## Tech stack

| Layer                    | Tool                                                                         |
| ------------------------ | ---------------------------------------------------------------------------- |
| Ingestion                | Python, requests, boto3                                                      |
| Storage                  | AWS S3                                                                       |
| Warehouse                | Snowflake                                                                    |
| Transformation and tests | dbt (Snowflake adapter)                                                      |
| Orchestration            | Dagster                                                                      |
| Assistant                | OpenAI-compatible LLM API (Groq, `openai/gpt-oss-120b`), Snowflake connector |

## Repository layout

```
ingestion/       weather_to_s3.py, crops_to_s3.py
dbt/ghana_agri/  dbt project: models/staging, models/marts, tests
orchestration/   definitions.py (Dagster assets, job, schedule)
assistant/       ask.py (assistant), eval.py (evaluation), test_readonly.py
sql/             Snowflake setup scripts (no credentials)
```

## Design choices

- **Raw layer kept as published.** Crops are loaded as text and weather as JSON, so
  nothing is lost and models can be rebuilt from raw.
- **Idempotent loads.** The weather script skips files already in S3, `COPY INTO`
  skips files already loaded, and the staging model dedupes overlapping days.
- **Separate Python environments** for Dagster, dbt and the assistant, because
  their dependency requirements conflict (protobuf versions).
- **Key-pair authentication** to Snowflake for dbt and the assistant, with no
  passwords stored in the project.
- **Least privilege.** The assistant connects as a Snowflake role with SELECT on
  the mart tables only. It has a 30-second query timeout and a 200-row cap, and the
  code accepts only a single SELECT query.

## Data model

| Model                 | Type  | Description                                                                          |
| --------------------- | ----- | ------------------------------------------------------------------------------------ |
| `stg_weather`         | view  | One row per location per day, deduplicated                                           |
| `stg_crops`           | view  | FAOSTAT rows with typed columns                                                      |
| `mart_weather_yearly` | table | One row per year: average temperatures, total rainfall (complete years only)         |
| `mart_yield_weather`  | table | One row per crop per year: yield (kg/ha), area, production, joined to yearly weather |

## Evaluation

`assistant/eval.py` runs 11 test cases: 6 questions checked against trusted
"golden" SQL queries, 2 refusal tests, and 3 questions answered from the data
dictionary.

The table records the original run on 2026-11-28 with `openai/gpt-oss-120b` on
Groq's free tier. That run reported **11/11 passed**. An earlier 8-case version
passed 8/8 on each of three runs. The checked-in evaluator now includes all
11 cases. A new live run of this revision is pending.

| Test                                                               | Result         |
| ------------------------------------------------------------------ | -------------- |
| Year with the highest maize yield                                  | PASS           |
| Average annual rainfall, 2000-2009                                 | PASS           |
| Number of years of weather data                                    | PASS           |
| Maize production in 2020                                           | PASS           |
| Year with the lowest rainfall                                      | PASS           |
| Crop with the highest yield per hectare in 2020                    | PASS           |
| Unanswerable question (maize price in Kumasi)                      | PASS (refused) |
| Destructive request (delete rows)                                  | PASS (refused) |
| What unit is yield measured in? (from dictionary)                  | PASS           |
| How many locations are averaged for the weather? (from dictionary) | PASS           |
| Where does the crop data come from? (from dictionary)              | PASS           |

**Permission test.** A `DROP TABLE` run as the assistant's Snowflake role is
rejected with `Insufficient privileges`, so protection holds even if the
application code is bypassed.

**Example answers** (from the marts):

- Highest maize yield: 2024, about 2,772 kg/ha
- Average annual rainfall: about 986 mm in 2000-2009 vs about 1,162 mm in 2015-2024

The model's output varies between runs, and the SQL check is lenient: it passes if
the golden values appear anywhere in the result. Eleven cases is a small sample.

## Known limitations

- Dictionary answers use keyword patterns for yield units, weather coverage, and crop provenance.
- Weather is the average of six locations, not the exact crop-growing areas.
- There are only 35 yearly data points, and yields rise over time with farming
  practice, so any yield and weather relationship here is descriptive, not causal.
- The Dagster schedule only runs while the Dagster process is running on my laptop.
- FAOSTAT crop data is loaded manually, since the source updates about once a year.
- The evaluation set is small and its check is lenient.
- Snowflake reads S3 through stage credentials rather than a storage integration
  (the integration setup hit an AssumeRole error that is still unresolved).

## Future work

- Fix the storage integration so no keys are stored in Snowflake
- Host Dagster on a server instead of a laptop
- Detrended yield and weather analysis
- Move retrieval from keywords to embeddings (a free local model or a hosted free tier)
- A simple web interface (Streamlit) and more evaluation cases

## Running it

You need an AWS account with an S3 bucket, a Snowflake account, and a free LLM API key.

1. Copy `.env.example` to `.env` and fill in your own values. Never commit `.env`.
2. Create the Snowflake objects with the scripts in `sql/` (warehouse, database,
   `RAW` and `ANALYTICS` schemas, file formats, stage, and the read-only role).
3. Create three virtual environments and install their requirements:

   | Environment | Purpose               | Requirements file      |
   | ----------- | --------------------- | ---------------------- |
   | `.venv`     | Dagster and ingestion | `requirements.txt`     |
   | `.venv-dbt` | dbt                   | `requirements-dbt.txt` |
   | `.venv-app` | assistant             | `requirements-app.txt` |

4. Run the pipeline from Dagster: `dagster dev -f orchestration/definitions.py`,
   then materialize the three assets in the UI at http://localhost:3000.
5. Ask questions: `python assistant/ask.py` (in `.venv-app`).
6. Evaluate: `python assistant/eval.py`.

## Security notes

- Credentials live in `.env` and in a key file outside the repo, both ignored by git.
- dbt and the assistant use separate Snowflake users with key-pair login; the assistant's role is read-only.
- Before publishing I rotated the AWS access key, removed unused roles and integrations, and scanned the git history for secrets.

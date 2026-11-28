import json
import os
import sys
import time
from datetime import date, timedelta

import boto3
import requests
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

REGIONS = {
    "accra": (5.6037, -0.1870),
    "kumasi": (6.6885, -1.6244),
    "tamale": (9.4034, -0.8424),
    "techiman": (7.5833, -1.9333),
    "wa": (10.0601, -2.5099),
    "ho": (6.6000, 0.4667),
}

API_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_VARS = "temperature_2m_max,temperature_2m_min,precipitation_sum"


def fetch_weather(lat, lon, start, end, retries=5):
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "daily": DAILY_VARS,
        "timezone": "GMT",
    }
    for attempt in range(1, retries + 1):
        resp = requests.get(API_URL, params=params, timeout=60)
        if resp.status_code == 429:
            wait = 60 * attempt
            print(f"Rate limited (429). Waiting {wait}s, retry {attempt}/{retries}...")
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError("Still rate limited after retries. Try again later.")


def already_uploaded(s3, bucket, key):
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError:
        return False


def upload_json(s3, bucket, key, payload):
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(payload).encode("utf-8"),
        ContentType="application/json",
    )


def main(start, end):
    bucket = os.environ["S3_BUCKET"]
    s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION"))

    for region, (lat, lon) in REGIONS.items():
        key = f"raw/weather/region={region}/{start}_{end}.json"
        if already_uploaded(s3, bucket, key):
            print(f"Skipping {region}, already in S3")
            continue
        data = fetch_weather(lat, lon, start, end)
        data["region"] = region
        upload_json(s3, bucket, key, data)
        print(f"Uploaded s3://{bucket}/{key}")
        time.sleep(10)  # be polite to the free API


if __name__ == "__main__":
    default_end = date.today() - timedelta(days=3)
    default_start = default_end - timedelta(days=29)
    start = sys.argv[1] if len(sys.argv) > 1 else default_start.isoformat()
    end = sys.argv[2] if len(sys.argv) > 2 else default_end.isoformat()
    main(start, end)
import os
from datetime import date

import boto3
from dotenv import load_dotenv
import pandas as pd

load_dotenv()

SOURCE_FILE = "data/Production_Crops_Livestock_E_All_Data_(Normalized).csv"
LOCAL_OUT = "data/ghana_production.csv"


def main():
    bucket = os.environ["S3_BUCKET"]
    df = pd.read_csv(SOURCE_FILE, encoding="latin-1", dtype=str)
    ghana = df[df["Area"]== "Ghana"]
    print(f"Filtered {len(ghana)} Ghana rows from {len(df)} total rows")
    ghana.to_csv(LOCAL_OUT, index=False, encoding="utf-8")

    key = (
        "raw/crops/faostat/country=Ghana/"
        f"ingest_date={date.today().isoformat()}/ghana_production.csv"
    )

    s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION"))
    s3.upload_file(LOCAL_OUT, bucket, key)  
    print(f"Uploaded s3://{bucket}/{key}")

if __name__ == "__main__":
    main()
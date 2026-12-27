import gzip
import json
import os
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo
import time

import boto3
from flight_aware_api import GetRequest
from airports import AIRPORTS

S3_PREFIX = "raw/flightaware"

s3 = boto3.client("s3")

def yesterday_date() -> tuple[str, str]:
    '''
    Yesterday's full UTC day, regardless of daylight savings.
    '''
    pst = ZoneInfo("America/Los_Angeles")
    today_midnight = datetime.now(pst).replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_midnight = today_midnight - timedelta(days=1)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return (
        yesterday_midnight.astimezone(UTC).strftime(fmt),
        today_midnight.astimezone(UTC).strftime(fmt)
    )

def build_key(date_window, airport) -> str:
    '''
    Building a the key for the S3 bucket for the daily flight data.
    date_window: "YYYY-MM-DD" format for yesterday's flight data.
    '''
    dt = date_window[:-10]
    return (
        f"{S3_PREFIX}/airport={airport.code}/"
        f"departures_{dt}.jsonl.gz"
    )

def handler(event, context, airports=AIRPORTS):
    event = event or {}
 
    bucket = os.environ.get("RAW_BUCKET")
    api_key = os.environ.get("FLIGHT_API_KEY")
    if not bucket:
        raise RuntimeError("RAW_BUCKET environment variable is not set")
    if not api_key:
        raise RuntimeError("FLIGHT_API_KEY environment variable is not set")
 
    min_start, max_end = yesterday_date()
    start = event.get("start", min_start)
    end = event.get("end", max_end)

    if context:
        print(
            f"Request {context.aws_request_id}: fetching {start} -> {end}, "
            f"{context.get_remaining_time_in_millis() / 1000:.0f}s remaining"
        )
    else:
        print("No context available for request")



    results = []
    
    for i, airport in enumerate(airports):
        if i > 0:
            time.sleep(62)
        
        flights = GetRequest(airport.code, api_key, start, end).get_flight_data()
        
        if not flights:
            raise RuntimeError(f"statusCode: 200, flights empty for {start} -> {end}.")
 
        ingested_at = datetime.now(UTC).isoformat()
 
        # JSON Lines: one flight per line, with an ingestion timestamp
        body = "\n".join(
            json.dumps({**flight, "_ingested_at": ingested_at}) for flight in flights
        )
    
        key = build_key(start, airport)
    
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=gzip.compress(body.encode("utf-8")),
            ContentType="application/x-ndjson",
            ContentEncoding="gzip",
        )
    
        print(f"Wrote {len(flights)} flights to s3://{bucket}/{key}")

        results.append({"airport": airport.code, "key": key, "record_count": len(flights)})

    return {
        "statusCode": 200,
        "bucket": bucket,
        "files": results,
        "window": {"start": start, "end": end},
    }
    
        
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta, UTC
import boto3
import os
import json

from airports import AIRPORTS
from athena_exporter import AthenaExporter, ViewSQL
from page_base import FrontPage
import pages

S3_PREFIX = "data/web"

VIEWS = [
    ViewSQL("web_top_delays_yesterday", "total_delay_secs DESC", 10),
    ViewSQL("web_top_delays_month", "total_delay_secs DESC", 10),
    ViewSQL("web_top_delays_flights_med", "median_delay_secs DESC", 10),
    ViewSQL("web_avg_delay_al_all", "avg_delay_year DESC", 8),
    ViewSQL("web_pct_delays_all", "pct_delayed_year DESC", 8),
    ViewSQL("web_total_flights_all", "num_flights_year DESC", 8),
    ViewSQL("web_yesterday_stats"),
    ViewSQL("web_month_stats"),
    ViewSQL("web_year_stats"),
    ViewSQL("web_total_delay_week"),
    ViewSQL("web_average_delay_week"),
    ViewSQL("web_num_flights_delayed_week"),
    ViewSQL("web_top_delays_flights_pct", 
            "pct_flights_delayed DESC, num_of_flights DESC",
            10),
    ViewSQL("web_airlines_list", "airline_name")
]

def handler(event, context, airports=AIRPORTS):
    '''
    Lambda handler that saves Athena queries in gold bucket 
    as JSON files.
    '''

    zone = ZoneInfo("America/Los_Angeles")
    data_date = (datetime.now(zone).date() - timedelta(days=1)).isoformat()
    bucket = os.environ.get("WEB_BUCKET")

    if not bucket:
        raise RuntimeError("WEB_BUCKET environment variable is not set")

    s3 = boto3.client("s3")

    if context:
        print(
            f"Request {context.aws_request_id}: fetching {data_date}, "
            f"{context.get_remaining_time_in_millis() / 1000:.0f}s remaining"
        )
    else:
        print("No context available for request")

    athena_exp = AthenaExporter(
        athena_client=boto3.client("athena"),
        workgroup="flight-aggregations",
        database="flights"
    )

    results = []

    for airport in airports:
        airport_views = athena_exp.fetch_views(VIEWS, airport.code)

        document = {
            "data_date": data_date,
            "views": airport_views,
            "generated_at": datetime.now(UTC).isoformat()
        }


        # JSON file
        key = f"{S3_PREFIX}/airport={airport.code}/{data_date}.json"

        s3.put_object(
                Bucket=bucket,
                Key=key,
                Body=json.dumps(document),
                ContentType="application/json"
            )

        print(f"Wrote {len(VIEWS)} views to s3://{bucket}/{key}")


        # Webpage files
        rendered_pages = pages.make_site(airport).render_all(document)

        for page_key, html in rendered_pages.items():
            complete_p_key = f"website/{airport.folder}/{page_key}"
            s3.put_object(
                Bucket=bucket,
                Key=complete_p_key,
                Body=html,
                ContentType="text/html; charset=utf-8",
                CacheControl="max-age=300"
            )
            print(f"Wrote page to s3://{bucket}/{complete_p_key}")

        results.append({"airport": airport.code, 
                        "key": key, 
                        "record_count": sum(len(rows) for rows in airport_views.values())})

    s3.put_object(Bucket=bucket, Key=f"website/{FrontPage.KEY}",
              Body=FrontPage(airports).render(data_date),
              ContentType="text/html; charset=utf-8", CacheControl="max-age=300")
    
    return {
        "statusCode": 200,
        "bucket": bucket,
        "files": results,
        "date": data_date
    }
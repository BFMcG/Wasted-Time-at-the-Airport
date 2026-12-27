import pytest
from pathlib import Path
from datetime import datetime, timedelta
from pyspark.sql.types import (
    IntegerType,
    StringType,
    StructField,
    StructType,
    TimestampType
)

###########################################################
#                   IMPORTANT MESSAGE:                    #
###########################################################

# If queires are run between 12:00am and 4:00am (or until
# the pipeline finishes) they will be empty because
# current_timestamp is being used to filter data, so the
# query will be looking for data that hasn't been ingested yet.



CORE_SCHEMA = StructType([
    StructField("origin_airport", StringType()),
    StructField("dt", StringType()),
    StructField("airline_code", StringType()),
    StructField("flight_number", StringType()),
    StructField("departure_delay", IntegerType()),
    StructField("runway_delay", IntegerType()),
    StructField("scheduled_off", TimestampType()),
    StructField("actual_off", TimestampType())
])

WEB_SCHEMA = StructType([
    StructField("origin_airport", StringType()),
    StructField("logo", StringType()),
    StructField("dt", StringType()),
    StructField("airline_code", StringType()),
    StructField("airline_name", StringType()),
    StructField("flight_number", StringType()),
    StructField("total_delay_secs", IntegerType()),
    StructField("gate_delay", IntegerType())
])

# Logo paths exactly as the airlines view builds them
UNITED = "images/logo/united.webp"
SOUTHWEST = "images/logo/southwest.webp"
DELTA = "images/logo/delta.webp"

# So pytest will run properly from inside test_files/
DIR = Path(__file__).parent.parent / "main" / "sql"

# Query dates from the day before (2026-01-02)
TEST_DATE = "2026-01-03"

def run_view(spark, sql_file):
    sql = (DIR / sql_file).read_text()
    sql = sql.replace("CREATE OR REPLACE VIEW", "CREATE OR REPLACE TEMP VIEW")
    sql = sql.replace("flights.", "")
    sql = sql.replace("date(current_timestamp AT TIME ZONE 'America/Los_Angeles')", f"DATE '{TEST_DATE}'")
    sql = sql.replace("date_diff('second',", "date_diff(second,")
    sql = sql.replace("AS VARCHAR)", "AS STRING)")
    spark.sql(sql)

@pytest.fixture()
def mock_airport_airlines(spark):
    run_view(spark, "core/00_airlines.sql")
    run_view(spark, "core/015_airport_airlines.sql")

@pytest.fixture()
def mock_core_airlines(spark, mock_airport_airlines):
    scheduled_off = datetime(2026, 1, 2, 8, 0)
    ontime_off = scheduled_off + timedelta(minutes=20)
    early_off = scheduled_off + timedelta(minutes=10)
    # 30 minute delay (50 minutes sitting on the runway)
    late_off = scheduled_off + timedelta(minutes=50)

    df = spark.createDataFrame(
        [
            # Short runway: runway_delay <= 1200
            ("KSAN", "2026-01-02", "UAL", "1234", 600, 600,
             scheduled_off, early_off),
            # Long runway: runway_delay > 1200
            ("KSAN", "2026-01-02", "UAL", "567", 600, 2400,
             scheduled_off, late_off),
            # Short departure: departure_delay <= 600
            ("KSAN", "2026-01-02", "SWA", "321", 120, 1200,
             scheduled_off, late_off),
            # Long departure: departure_delay > 600
            ("KSAN", "2026-01-02", "SWA", "321", 1200, 1200,
             scheduled_off, late_off),
            # Zero departure delay
            ("KSAN", "2026-01-02", "DAL", "890", 0, 1200,
             scheduled_off, ontime_off),
            # Long runway and departure
            ("KSAN", "2026-01-02", "SWA", "777", 1200, 2400,
             scheduled_off, late_off),
            # Null runway_delay actual - scheduled <= 20
            ("KSAN", "2026-01-02", "DAL", "3333", 600, None,
             scheduled_off, ontime_off),
            # Null runway_delay actual - scheduled > 20
            ("KSAN", "2026-01-02", "DAL", "5555", 600, None,
             scheduled_off, late_off),
            # Null runway_delay, large gate_delay
            ("KSAN", "2026-01-02", "UAL", "4321", 2400, None,
             scheduled_off, late_off),
            # Negative delay: flight left early
            ("KSAN", "2026-01-02", "SWA", "222", -120, 1200,
             scheduled_off, ontime_off),
            # Airline that isn't included with airport
            ("KSAN", "2026-01-02", "ACA", "4444", 600, 1200,
             scheduled_off, ontime_off)
        ],
        CORE_SCHEMA
    )

    df.createOrReplaceTempView("silver_flights")
    run_view(spark, "core/01_airline_delay_time.sql")

    return df

@pytest.fixture()
def mock_web_airlines(spark):

    df = spark.createDataFrame(
        [
            # Zero Delay
            ("KSAN", UNITED, "2026-01-02", "UAL", "United", "1234", 0, 0),
            # Zero Delay, different day
            ("KSAN", UNITED, "2026-01-01", "UAL", "United", "1234", 0, 0),
            # Large Delay
            ("KSAN", UNITED, "2026-01-02", "UAL", "United", "567", 14461, 600),
            # Over 24 hour delay
            ("KSAN", UNITED, "2026-01-02", "UAL", "United", "999", 90061, 900),
            # Short Delay
            ("KSAN", SOUTHWEST, "2026-01-02", "SWA", "Southwest", "321", 300, 300),
            # Medium Delay
            ("KSAN", DELTA, "2026-01-02", "DAL", "Delta", "456", 3661, 600),
            # Same Flight, different day
            ("KSAN", DELTA, "2026-01-01", "DAL", "Delta", "456", 7322, 600),
            # Flight from the previous day
            ("KSAN", SOUTHWEST, "2026-01-01", "SWA", "Southwest", "654", 7261, 600),
            # Flight from only different year
            ("KSAN", DELTA, "2025-01-02", "DAL", "Delta", "000", 25000, 600),
            # Flight from different year/month/day
            ("KSAN", UNITED, "2025-12-31", "UAL", "United", "111", 50000, 600),
            # Same airline + flight number, but a different airport
            ("KLAX", UNITED, "2026-01-02", "UAL", "United", "567", 0, 0)
        ],
        WEB_SCHEMA
    )

    df.createOrReplaceTempView("airlines_tracked")
    return df

@pytest.mark.usefixtures("mock_core_airlines")
def test_airlines_tracked(spark):
    df = spark.sql(
        '''
        SELECT origin_airport, logo, airline_code, flight_number,
        airline_name, total_delay_secs
        FROM airlines_tracked
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", UNITED, "UAL", "1234", "United", 0),
        ("KSAN", UNITED, "UAL", "567", "United", 1200),
        ("KSAN", SOUTHWEST, "SWA", "321", "Southwest", 0),
        ("KSAN", SOUTHWEST, "SWA", "321", "Southwest", 600),
        ("KSAN", DELTA, "DAL", "890", "Delta", 0),
        ("KSAN", SOUTHWEST, "SWA", "777", "Southwest", 1800),
        ("KSAN", DELTA, "DAL", "3333", "Delta", 0),
        ("KSAN", DELTA, "DAL", "5555", "Delta", 1200),
        ("KSAN", UNITED, "UAL", "4321", "United", 1800),
        ("KSAN", SOUTHWEST, "SWA", "222", "Southwest", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_yesterday(spark):
    run_view(spark, "web/10_top_delays_yesterday.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, logo, airline_name,
        flight_number, total_delay_secs
        FROM web_top_delays_yesterday
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", UNITED, "United", "999", 90061),
        ("KSAN", UNITED, "United", "567", 14461),
        ("KSAN", DELTA, "Delta", "456", 3661),
        ("KSAN", SOUTHWEST, "Southwest", "321", 300),
        ("KSAN", UNITED, "United", "1234", 0),
        ("KLAX", UNITED, "United", "567", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_month(spark):
    run_view(spark, "web/11_top_delays_month.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, logo, dt,
        airline_name, flight_number, total_delay_secs
        FROM web_top_delays_month
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", UNITED, "2026-01-02", "United", "999", 90061),
        ("KSAN", UNITED, "2026-01-02", "United", "567", 14461),
        ("KSAN", DELTA, "2026-01-01", "Delta", "456", 7322),
        ("KSAN", SOUTHWEST, "2026-01-01", "Southwest", "654", 7261),
        ("KSAN", DELTA, "2026-01-02", "Delta", "456", 3661),
        ("KSAN", SOUTHWEST, "2026-01-02", "Southwest", "321", 300),
        ("KSAN", UNITED, "2026-01-02", "United", "1234", 0),
        ("KSAN", UNITED, "2026-01-01", "United", "1234", 0),
        ("KLAX", UNITED, "2026-01-02", "United", "567", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_flights_med(spark):
    run_view(spark, "web/12_top_delays_flights_med.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, logo,
        airline_name, flight_number,
        num_of_flights, median_delay_secs
        FROM web_top_delays_flights_med
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", DELTA, "Delta", "456", 2, 5492),
        ("KSAN", UNITED, "United", "1234", 2, 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_avg_delay_al_all(spark):
    run_view(spark, "web/13_avg_delay_al_all.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, logo,
        airline_name, avg_delay_yest,
        avg_delay_month, avg_delay_year
        FROM web_avg_delay_al_all
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", UNITED, "United", 34841, 26131, 26131),
        ("KSAN", SOUTHWEST, "Southwest", 300, 3781, 3781),
        ("KSAN", DELTA, "Delta", 3661, 5492, 5492),
        ("KLAX", UNITED, "United", 0, 0, 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_pct_delays_all(spark):
    run_view(spark, "web/14_pct_delays_all.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, logo,
        airline_name, pct_delayed_yest,
        pct_delayed_month, pct_delayed_year
        FROM web_pct_delays_all
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", UNITED, "United", 66.67, 50.0, 50.0),
        ("KSAN", SOUTHWEST, "Southwest", 100.0, 100.0, 100.0),
        ("KSAN", DELTA, "Delta", 100.0, 100.0, 100.0),
        ("KLAX", UNITED, "United", 0.0, 0.0, 0.0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_total_flights_all(spark):
    run_view(spark, "web/15_total_flights_all.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, logo,
        airline_name, num_flights_yest,
        num_flights_month, num_flights_year
        FROM web_total_flights_all
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", UNITED, "United", 3, 4, 4),
        ("KSAN", SOUTHWEST, "Southwest", 1, 2, 2),
        ("KSAN", DELTA, "Delta", 1, 2, 2),
        ("KLAX", UNITED, "United", 1, 1, 1)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_yesterday_stats(spark):
    run_view(spark, "web/16_yesterday_stats.sql")

    df = spark.sql(
        '''
        SELECT delayed_flights_yest, days_wasted,
        hours_wasted, minutes_wasted, secs_wasted,
        pct_delayed_yest
        FROM web_yesterday_stats
        WHERE origin_airport = 'KSAN'
        '''
    ).collect()

    row = tuple(df[0])

    expected = (4, 1, 6, 8, 3, 80.0)

    assert row == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_month_stats(spark):
    run_view(spark, "web/17_month_stats.sql")

    df = spark.sql(
        '''
        SELECT total_hours_at_gate,
        avg_delay_month_secs
        FROM web_month_stats
        WHERE origin_airport = 'KSAN'
        '''
    ).collect()

    row = tuple(df[0])

    expected = (1, 15383)

    assert row == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_year_stats(spark):
    run_view(spark, "web/18_year_stats.sql")

    df = spark.sql(
        '''
        SELECT total_hours_wasted, trips_ny_to_lon,
        delayed_flights
        FROM web_year_stats
        WHERE origin_airport = 'KSAN'
        '''
    ).collect()

    rows = tuple(df[0])

    expected = (34, 4, 6)

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_total_delay_week(spark):
    run_view(spark, "web/19_total_delay_week.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, dt, sum_delay_secs
        FROM web_total_delay_week
        '''
    ).collect()

    rows = sorted(
            tuple(r) for r in df
        )

    expected = sorted([
        ("KSAN", "2025-12-31", 50000),
        ("KSAN", "2026-01-01", 14583),
        ("KSAN", "2026-01-02", 108483),
        ("KLAX", "2026-01-02", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_average_delay_week(spark):
    run_view(spark, "web/20_average_delay_week.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, dt, avg_delay_secs
        FROM web_average_delay_week
        '''
    ).collect()

    rows = sorted(
                tuple(r) for r in df
            )

    expected = sorted([
        ("KSAN", "2025-12-31", 50000),
        ("KSAN", "2026-01-01", 4861),
        ("KSAN", "2026-01-02", 21697),
        ("KLAX", "2026-01-02", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_num_flights_delayed_week(spark):
    run_view(spark, "web/21_num_flights_delayed_week.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, dt, num_flights_delayed
        FROM web_num_flights_delayed_week
        '''
    ).collect()

    rows = sorted(
                tuple(r) for r in df
            )

    expected = sorted([
        ("KSAN", "2025-12-31", 1),
        ("KSAN", "2026-01-01", 2),
        ("KSAN", "2026-01-02", 4),
        ("KLAX", "2026-01-02", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_flights_pct(spark):
    run_view(spark, "web/22_top_delays_flights_pct.sql")

    df = spark.sql(
        '''
        SELECT origin_airport, logo,
        airline_name, flight_number,
        num_of_flights, pct_flights_delayed
        FROM web_top_delays_flights_pct
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("KSAN", DELTA, "Delta", "456", 2, 100.0),
        ("KSAN", UNITED, "United", "1234", 2, 0.0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_airport_airlines")
def test_airlines_list(spark):
    run_view(spark, "web/23_airlines_list.sql")

    df = spark.sql(
        '''
        SELECT airline_name, full_name
        FROM web_airlines_list
        WHERE origin_airport = 'KSAN'
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("Southwest", "images/full_name/southwest.webp"),
        ("Alaska/Horizon", "images/full_name/alaska.webp"),
        ("SkyWest", "images/full_name/skywest.webp"),
        ("United", "images/full_name/united.webp"),
        ("American", "images/full_name/american.webp"),
        ("Delta", "images/full_name/delta.webp"),
        ("Frontier", "images/full_name/frontier.webp"),
        ("JetBlue", "images/full_name/jetblue.webp")
    ])

    assert rows == expected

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
    StructField("dt", StringType()),
    StructField("airline_code", StringType()),
    StructField("flight_number", StringType()),
    StructField("departure_delay", IntegerType()),
    StructField("runway_delay", IntegerType()),
    StructField("scheduled_off", TimestampType()),
    StructField("actual_off", TimestampType())
])

WEB_SCHEMA = StructType([
    StructField("dt", StringType()),
    StructField("airline_code", StringType()),
    StructField("airline_name", StringType()),
    StructField("flight_number", StringType()),
    StructField("total_delay_secs", IntegerType()),
    StructField("gate_delay", IntegerType())
])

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
    spark.sql(sql)

@pytest.fixture()
def mock_core_airlines(spark):
    scheduled_off = datetime(2026, 1, 2, 8, 0)
    ontime_off = scheduled_off + timedelta(minutes=20)
    early_off = scheduled_off + timedelta(minutes=10)
    # 30 minute delay (50 minutes sitting on the runway)
    late_off = scheduled_off + timedelta(minutes=50)

    df = spark.createDataFrame(
        [
            # Short runway: runway_delay <= 1200
            ("2026-01-02", "UAL", "1234", 600, 600,
             scheduled_off, early_off),
            # Long runway: runway_delay > 1200
            ("2026-01-02", "UAL", "567", 600, 2400,
             scheduled_off, late_off),
            # Short departure: departure_delay <= 600
            ("2026-01-02", "SWA", "321", 120, 1200,
             scheduled_off, late_off),
            # Long departure: departure_delay > 600
            ("2026-01-02", "SWA", "321", 1200, 1200,
             scheduled_off, late_off),
            # Zero departure delay
            ("2026-01-02", "DAL", "890", 0, 1200,
             scheduled_off, ontime_off),
            # Long runway and departure
            ("2026-01-02", "SWA", "777", 1200, 2400,
             scheduled_off, late_off),
            # Null runway_delay actual - scheduled <= 20
            ("2026-01-02", "DAL", "3333", 600, None,
             scheduled_off, ontime_off),
            # Null runway_delay actual - scheduled > 20
            ("2026-01-02", "DAL", "5555", 600, None,
             scheduled_off, late_off),
            # Null runway_delay, large gate_delay
            ("2026-01-02", "UAL", "4321", 2400, None,
             scheduled_off, late_off),
            # Negative delay: flight left early
            ("2026-01-02", "SWA", "222", -120, 1200,
             scheduled_off, ontime_off),
            # Unwanted airline
            ("2026-01-02", "XYZ", "4444", 600, 1200,
             scheduled_off, ontime_off)
        ],
        CORE_SCHEMA 
    )

    df.createOrReplaceTempView("silver_flights")
    run_view(spark, "core/00_airlines.sql")
    run_view(spark, "core/01_airlines_tracked.sql")
    return df

@pytest.fixture()
def mock_web_airlines(spark):

    df = spark.createDataFrame(
        [
            # Zero Delay
            ("2026-01-02", "UAL", "United", "1234", 0, 0),
            # Zero Delay, different day
            ("2026-01-01", "UAL", "United", "1234", 0, 0),
            # Large Delay
            ("2026-01-02", "UAL", "United", "567", 14461, 600),
            # Over 24 hour delay
            ("2026-01-02", "UAL", "United", "999", 90061, 900),
            # Short Delay
            ("2026-01-02", "SWA", "Southwest", "321", 300, 300),
            # Medium Delay
            ("2026-01-02", "DAL", "Delta", "456", 3661, 600),
            # Same Flight, different day
            ("2026-01-01", "DAL", "Delta", "456", 7322, 600),
            # Flight from the previous day
            ("2026-01-01", "SWA", "Southwest", "654", 7261, 600),
            # Flight from only different year
            ("2025-01-02", "DAL", "Delta", "000", 25000, 600),
            # Flight from different year/month/day
            ("2025-12-31", "UAL", "United", "111", 50000, 600)
        ],
        WEB_SCHEMA 
    )

    df.createOrReplaceTempView("airlines_tracked")
    return df

@pytest.mark.usefixtures("mock_core_airlines")
def test_airlines_tracked(spark):
    df = spark.sql(
        '''
        SELECT airline_code, flight_number, 
        airline_name, total_delay_secs
        FROM airlines_tracked
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("UAL", "1234", "United", 0),
        ("UAL", "567", "United", 1200),
        ("SWA", "321", "Southwest", 0),
        ("SWA", "321", "Southwest", 600),
        ("DAL", "890", "Delta", 0),
        ("SWA", "777", "Southwest", 1800),
        ("DAL", "3333", "Delta", 0),
        ("DAL", "5555", "Delta", 1200),
        ("UAL", "4321", "United", 1800),
        ("SWA", "222", "Southwest", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_yesterday(spark):
    run_view(spark, "web/10_top_delays_yesterday.sql")

    df = spark.sql(
        '''
        SELECT airline_name, 
        flight_number, total_delay_secs
        FROM web_top_delays_yesterday
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("United", "999", 90061),
        ("United", "567", 14461),
        ("Delta", "456", 3661),
        ("Southwest", "321", 300),
        ("United", "1234", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_month(spark):
    run_view(spark, "web/11_top_delays_month.sql")

    df = spark.sql(
        '''
        SELECT dt, airline_name, 
        flight_number, total_delay_secs
        FROM web_top_delays_month
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("2026-01-02", "United", "999", 90061),
        ("2026-01-02", "United", "567", 14461),
        ("2026-01-01", "Delta", "456", 7322),
        ("2026-01-01", "Southwest", "654", 7261),
        ("2026-01-02", "Delta", "456", 3661),
        ("2026-01-02", "Southwest", "321", 300),
        ("2026-01-02", "United", "1234", 0),
        ("2026-01-01", "United", "1234", 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_flights_med(spark):
    run_view(spark, "web/12_top_delays_flights_med.sql")

    df = spark.sql(
        '''
        SELECT airline_name, flight_number, 
        num_of_flights, median_delay_secs
        FROM web_top_delays_flights_med
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("Delta", "456", 2, 5492),
        ("United", "1234", 2, 0)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_avg_delay_al_all(spark):
    run_view(spark, "web/13_avg_delay_al_all.sql")

    df = spark.sql(
        '''
        SELECT airline_name, avg_delay_yest, 
        avg_delay_month, avg_delay_year
        FROM web_avg_delay_al_all
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("United", 34841, 26131, 26131),
        ("Southwest", 300, 3781, 3781),
        ("Delta", 3661, 5492, 5492)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_pct_delays_all(spark):
    run_view(spark, "web/14_pct_delays_all.sql")

    df = spark.sql(
        '''
        SELECT airline_name, pct_delayed_yest, 
        pct_delayed_month, pct_delayed_year
        FROM web_pct_delays_all
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("United", 66.67, 50.0, 50.0),
        ("Southwest", 100.0, 100.0, 100.0),
        ("Delta", 100.0, 100.0, 100.0),
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_total_flights_all(spark):
    run_view(spark, "web/15_total_flights_all.sql")

    df = spark.sql(
        '''
        SELECT airline_name, num_flights_yest, 
        num_flights_month, num_flights_year
        FROM web_total_flights_all
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("United", 3, 4, 4),
        ("Southwest", 1, 2, 2),
        ("Delta", 1, 2, 2),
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
        SELECT dt, sum_delay_secs
        FROM web_total_delay_week
        '''
    ).collect()

    rows = sorted(
            tuple(r) for r in df
        )

    expected = sorted([
        ("2025-12-31", 50000),
        ("2026-01-01", 14583),
        ("2026-01-02", 108483)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_average_delay_week(spark):
    run_view(spark, "web/20_average_delay_week.sql")

    df = spark.sql(
        '''
        SELECT dt, avg_delay_secs
        FROM web_average_delay_week
        '''
    ).collect()

    rows = sorted(
                tuple(r) for r in df
            )

    expected = sorted([
        ("2025-12-31", 50000),
        ("2026-01-01", 4861),
        ("2026-01-02", 21697)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_num_flights_delayed_week(spark):
    run_view(spark, "web/21_num_flights_delayed_week.sql")

    df = spark.sql(
        '''
        SELECT dt, num_flights_delayed
        FROM web_num_flights_delayed_week
        '''
    ).collect()

    rows = sorted(
                tuple(r) for r in df
            )

    expected = sorted([
        ("2025-12-31", 1),
        ("2026-01-01", 2),
        ("2026-01-02", 4)
    ])

    assert rows == expected

@pytest.mark.usefixtures("mock_web_airlines")
def test_top_delays_flights_pct(spark):
    run_view(spark, "web/22_top_delays_flights_pct.sql")

    df = spark.sql(
        '''
        SELECT airline_name, flight_number, 
        num_of_flights, pct_flights_delayed
        FROM web_top_delays_flights_pct
        '''
    ).collect()

    rows = sorted(
        tuple(r) for r in df
    )

    expected = sorted([
        ("Delta", "456", 2, 100.0),
        ("United", "1234", 2, 0.0)
    ])

    assert rows == expected
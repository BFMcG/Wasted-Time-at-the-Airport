CREATE OR REPLACE VIEW flights.web_yesterday_stats as
with tds as (
    SELECT origin_airport,
        SUM(CASE WHEN total_delay_secs > 0 THEN 1 ELSE 0 END) as delayed_flights_yest,
        COUNT(*) as total_flights_yest,
        SUM(total_delay_secs) as sum_delay_secs
    FROM flights.airlines_tracked
    WHERE dt = date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day
    GROUP BY origin_airport
)

SELECT origin_airport, delayed_flights_yest,
    CAST(sum_delay_secs / 86400 as INT)        as days_wasted,
    CAST(sum_delay_secs % 86400 / 3600 as INT) as hours_wasted,
    CAST(sum_delay_secs % 3600 / 60 as INT)    as minutes_wasted,
    CAST(sum_delay_secs % 60 as INT)           as secs_wasted,
    ROUND(100.0 * CAST(delayed_flights_yest as DOUBLE) 
        / total_flights_yest, 2) as pct_delayed_yest
FROM tds


CREATE OR REPLACE VIEW flights.web_pct_delays_all as
WITH params as (
    SELECT date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day as yest
),

year_flights as (
    SELECT a.origin_airport,
        a.logo,
        a.airline_name,
        a.dt,
        a.total_delay_secs,
        p.yest
    FROM flights.airlines_tracked a
    CROSS JOIN params p
    WHERE a.dt >= date_trunc('year', p.yest)
    AND a.dt <= p.yest
)

SELECT origin_airport, logo, airline_name,
    ROUND(100.0 * CAST(
        SUM(CASE WHEN dt = yest AND total_delay_secs > 0 THEN 1 ELSE 0 END) as DOUBLE) 
        / COUNT(CASE WHEN dt = yest THEN total_delay_secs END), 2) as pct_delayed_yest,
    ROUND(100.0 * CAST(
        SUM(CASE WHEN dt >= date_trunc('month', yest) AND total_delay_secs > 0 THEN 1 ELSE 0 END) as DOUBLE) 
        / COUNT(CASE WHEN dt >= date_trunc('month', yest) THEN total_delay_secs END), 2) as pct_delayed_month,
    ROUND(100.0 * CAST(
        SUM(CASE WHEN total_delay_secs > 0 THEN 1 ELSE 0 END) as DOUBLE) 
        / COUNT(total_delay_secs), 2) as pct_delayed_year
FROM year_flights
GROUP BY origin_airport, logo, airline_name
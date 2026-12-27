CREATE OR REPLACE VIEW flights.web_avg_delay_al_all as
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
    CAST(ROUND(AVG(CASE WHEN dt = yest
        THEN total_delay_secs END)) as INT) as avg_delay_yest,
    CAST(ROUND(AVG(CASE WHEN dt >= date_trunc('month', yest)
        THEN total_delay_secs END)) as INT) as avg_delay_month,
    CAST(ROUND(AVG(total_delay_secs)) as INT) as avg_delay_year
FROM year_flights
GROUP BY origin_airport, logo, airline_name

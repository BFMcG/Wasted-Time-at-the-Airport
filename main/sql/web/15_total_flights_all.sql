CREATE OR REPLACE VIEW flights.web_total_flights_all as
WITH params as (
    SELECT date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day as yest
),

year_flights as (
    SELECT a.airline_name,
        a.dt,
        a.total_delay_secs,
        p.yest
    FROM flights.airlines_tracked a
    CROSS JOIN params p
    WHERE a.dt >= date_trunc('year', p.yest)
    AND a.dt <= p.yest
)

SELECT airline_name,
    SUM(CASE WHEN dt = yest THEN 1 ELSE 0 END) as num_flights_yest,
    SUM(CASE WHEN dt >= date_trunc('month', yest) THEN 1 ELSE 0 END) as num_flights_month,
    COUNT(*) as num_flights_year
FROM year_flights
GROUP BY airline_name
ORDER BY num_flights_year DESC
LIMIT 8
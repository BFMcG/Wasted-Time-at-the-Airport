CREATE OR REPLACE VIEW flights.web_top_delays_flights_pct as
SELECT origin_airport, logo, airline_name, flight_number,
    COUNT(*) as num_of_flights,
    -- Percent of specific flights delayed
    ROUND(100.0 * CAST(
        SUM(CASE WHEN total_delay_secs > 0 THEN 1 ELSE 0 END) as DOUBLE) 
        / COUNT(total_delay_secs), 2) as pct_flights_delayed
FROM flights.airlines_tracked
WHERE dt >= date_trunc('month',
    date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day)
GROUP BY origin_airport, logo, airline_name, flight_number
-- Incrementing number of flights seen until 10
HAVING COUNT(*) >= LEAST(10,
    DAY(date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day))
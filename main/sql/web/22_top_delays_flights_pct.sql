CREATE OR REPLACE VIEW flights.web_top_delays_flights_pct as
SELECT airline_name, flight_number,
    COUNT(*) as num_of_flights,
    -- Percent of specific flights delayed
    ROUND(100.0 * CAST(
        SUM(CASE WHEN total_delay_secs > 0 THEN 1 ELSE 0 END) as DOUBLE) 
        / COUNT(total_delay_secs), 2) as pct_flights_delayed
FROM flights.airlines_tracked
WHERE dt >= date_trunc('month',
    date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day)
GROUP BY airline_name, flight_number
HAVING COUNT(*) >= LEAST(5,
    DAY(date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day))
ORDER BY pct_flights_delayed DESC, num_of_flights DESC
LIMIT 10
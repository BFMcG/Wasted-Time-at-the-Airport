CREATE OR REPLACE VIEW flights.web_top_delays_flights as
SELECT airline_name, flight_number,
    CAST(ROUND(AVG(total_delay_secs)) as INT) as average_delay_secs,
    COUNT(*) as num_of_flights
FROM flights.airlines_tracked
WHERE dt >= date_trunc('month', 
    date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day)
    -- Only looking at flights that had a delay
GROUP BY airline_name, flight_number
-- Incrementing number of flights seen until 5
HAVING COUNT(*) >= LEAST(5,
    DAY(date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day))
ORDER BY average_delay_secs DESC
LIMIT 10
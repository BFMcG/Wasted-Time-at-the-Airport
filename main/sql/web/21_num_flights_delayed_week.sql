CREATE OR REPLACE VIEW flights.web_num_flights_delayed_week as
SELECT origin_airport, 
    CAST(dt as VARCHAR(10)) as dt, 
    SUM(CASE WHEN total_delay_secs > 0 THEN 1 ELSE 0 END) as num_flights_delayed
FROM flights.airlines_tracked
WHERE dt BETWEEN date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '7' day
    AND date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day
GROUP BY origin_airport, dt
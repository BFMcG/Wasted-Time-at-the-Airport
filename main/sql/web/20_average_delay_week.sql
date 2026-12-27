CREATE OR REPLACE VIEW flights.web_average_delay_week as
SELECT origin_airport, 
    CAST(dt as VARCHAR(10)) as dt, 
    CAST(ROUND(AVG(total_delay_secs)) as INT) as avg_delay_secs
FROM flights.airlines_tracked
WHERE dt BETWEEN date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '7' day
    AND date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day
GROUP BY origin_airport, dt
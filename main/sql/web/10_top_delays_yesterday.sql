CREATE OR REPLACE VIEW flights.web_top_delays_yesterday as
SELECT airline_name, flight_number, total_delay_secs
FROM flights.airlines_tracked
WHERE dt = date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day
ORDER BY total_delay_secs DESC
LIMIT 10

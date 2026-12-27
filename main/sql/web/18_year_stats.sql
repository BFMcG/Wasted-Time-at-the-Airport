CREATE OR REPLACE VIEW flights.web_year_stats as
SELECT origin_airport,
    CAST(SUM(total_delay_secs) / 3600 as INT) as total_hours_wasted,
    CAST(SUM(total_delay_secs) / 3600 / 7 as INT) as trips_ny_to_lon,
    SUM(CASE WHEN total_delay_secs > 0 THEN 1 ELSE 0 END) as delayed_flights
FROM flights.airlines_tracked
WHERE dt >= date_trunc('year', date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day)
GROUP BY origin_airport
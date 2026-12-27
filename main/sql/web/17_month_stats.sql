CREATE OR REPLACE VIEW flights.web_month_stats as
SELECT origin_airport,
    CAST(SUM(gate_delay) / 3600 as INT) as total_hours_at_gate,
    CAST(ROUND(AVG(total_delay_secs)) as INT) as avg_delay_month_secs
FROM flights.airlines_tracked
WHERE dt >= date_trunc('month', date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day)
GROUP BY origin_airport
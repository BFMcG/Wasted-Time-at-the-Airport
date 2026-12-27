CREATE OR REPLACE VIEW flights.web_top_delays_flights_med as
WITH month_rank_flights as (
    SELECT origin_airport, logo, airline_name, flight_number, total_delay_secs,
        ROW_NUMBER() OVER (PARTITION BY origin_airport, airline_name, flight_number
                            ORDER BY total_delay_secs) as s_rank,
        COUNT(*) OVER (PARTITION BY origin_airport, airline_name, flight_number) as n
    FROM flights.airlines_tracked
    WHERE dt >= date_trunc('month',
        date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day)
)


SELECT origin_airport, logo, airline_name, flight_number,
    COUNT(*) as num_of_flights,
    -- Median of specific flights delay
    -- Finding the middle s_rank(s)
    -- n / 2 < s_rank < (n + 2) / 2   -->   n < s_rank * 2 < n + 2
    -- check if double the s_rank is between total flights and total flights + 2
    -- Then average the found rank(s) total_delay_secs
    CAST(ROUND(AVG(CASE WHEN s_rank * 2 BETWEEN n and n + 2
                    THEN total_delay_secs END)) AS INT) as median_delay_secs
FROM month_rank_flights
GROUP BY origin_airport, logo, airline_name, flight_number
-- Incrementing number of flights seen until 10
HAVING COUNT(*) >= LEAST(10,
    DAY(date(current_timestamp AT TIME ZONE 'America/Los_Angeles') - interval '1' day))

CREATE OR REPLACE VIEW flights.web_airlines_list AS
SELECT DISTINCT aa.origin_airport, a.airline_name, a.full_name
FROM flights.airport_airlines aa
JOIN flights.airlines a
    ON aa.airline_name = a.airline_name
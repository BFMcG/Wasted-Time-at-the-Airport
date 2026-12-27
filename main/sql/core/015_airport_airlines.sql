CREATE OR REPLACE VIEW flights.airport_airlines AS
SELECT origin_airport, airline_name
FROM (
    VALUES
        ('KSAN', 'Southwest'),
        ('KSAN', 'Alaska/Horizon'),
        ('KSAN', 'SkyWest'),
        ('KSAN', 'United'),
        ('KSAN', 'American'),
        ('KSAN', 'Delta'),
        ('KSAN', 'Frontier'),
        ('KSAN', 'JetBlue'),
        ('KLAX', 'Southwest'),
        ('KLAX', 'Alaska/Horizon'),
        ('KLAX', 'SkyWest'),
        ('KLAX', 'United'),
        ('KLAX', 'American'),
        ('KLAX', 'Delta'),
        ('KLAX', 'Air Canada'),
        ('KLAX', 'JetBlue')
) AS t (origin_airport, airline_name)
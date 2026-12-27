CREATE OR REPLACE VIEW flights.airlines as
SELECT airline_code, 
    airline_name,
    concat('images/full_name/', image, '.webp') AS full_name,
    concat('images/logo/', image, '.webp')      AS logo
FROM (
    VALUES
        ('SWA', 'Southwest',      'southwest'),
        ('ASA', 'Alaska/Horizon', 'alaska'),
        ('QXE', 'Alaska/Horizon', 'alaska'),
        ('SKW', 'SkyWest',        'skywest'),
        ('UAL', 'United',         'united'),
        ('AAL', 'American',       'american'),
        ('DAL', 'Delta',          'delta'),
        ('FFT', 'Frontier',       'frontier'),
        ('JBU', 'JetBlue',        'jetblue'),
        ('ACA', 'Air Canada',     'aircanada')
) as t (airline_code, airline_name, image)
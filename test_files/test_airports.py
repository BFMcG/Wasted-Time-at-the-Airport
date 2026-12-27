import pytest

from airports import Airport, AIRPORTS


def test_airport_attributes():
    '''
    Tests an Airport stores its code and name.
    '''
    airport = Airport("KSAN", "San Diego")

    assert airport.code == "KSAN"
    assert airport.name == "San Diego"


def test_folder_is_lowercase_code():
    '''
    Tests folder is the code in lowercase,
    and follows the code if it changes.
    '''
    airport = Airport("KSAN", "San Diego")
    assert airport.folder == "ksan"

    airport.code = "KLAX"
    assert airport.folder == "klax"


@pytest.mark.parametrize("airport", AIRPORTS, ids=lambda a: a.code)
def test_airport_codes_are_icao(airport):
    '''
    Tests every tracked airport uses a 4 letter, uppercase ICAO code
    (what FlightAware's URL and the SQL origin_airport expect).
    '''
    assert len(airport.code) == 4
    assert airport.code.isalpha()
    assert airport.code.isupper()
    assert airport.name


def test_airports_are_unique():
    '''
    Tests no two airports share a code, so no two
    write to the same S3 key or website folder.
    '''
    codes = [airport.code for airport in AIRPORTS]
    assert len(codes) == len(set(codes))
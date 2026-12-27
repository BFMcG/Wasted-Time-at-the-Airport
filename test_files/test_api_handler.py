import gzip
import json
import os
from datetime import datetime, UTC
from unittest.mock import patch

import pytest

os.environ.setdefault("AWS_DEFAULT_REGION", "us-west-2")

import api_handler
from airports import Airport


# handler test fixtures
@pytest.fixture
def mock_airports():
    return (
        Airport("KSAN", "San Diego"),
        Airport("KLAX", "Los Angeles")
    )


@pytest.fixture
def mock_flights():
    return [
        {"fa_flight_id": "FLT1", "ident": "SWA100", "origin": "KSAN", "destination": "KLAX"},
        {"fa_flight_id": "FLT2", "ident": "UAL200", "origin": "KSAN", "destination": "KSFO"},
    ]

@pytest.fixture
def mock_window():
    return {"start": "2026-01-01T07:00:00Z", "end": "2026-01-02T07:00:00Z"}

@pytest.fixture
def mock_dates():
    return [
        # During daylight
        (datetime(2026, 10, 25, 10, 0, tzinfo=UTC),
         ("2026-10-24T07:00:00Z", "2026-10-25T07:00:00Z")),
        # After daylight
        (datetime(2026, 12, 15, 10, 0, tzinfo=UTC),
         ("2026-12-14T08:00:00Z", "2026-12-15T08:00:00Z")),
        # Pre daylight next year
        (datetime(2027, 2, 2, 10, 0, tzinfo=UTC),
         ("2027-02-01T08:00:00Z", "2027-02-02T08:00:00Z")),
        # Daylight next year
        (datetime(2027, 8, 2, 10, 0, tzinfo=UTC),
         ("2027-08-01T07:00:00Z", "2027-08-02T07:00:00Z"))
    ]

@pytest.fixture
def freeze_time():
    '''
    Freeze datetime for testing yesterday date.
    '''
    with patch("api_handler.datetime") as fake_datetime:
        def set_now(now):
            fake_datetime.now.side_effect = lambda tz=None: now.astimezone(tz) if tz else now
        yield set_now

@pytest.fixture
def mock_sleep():
    '''
    Replaces time.sleep so tests don't wait 62 seconds.
    '''
    with patch("api_handler.time.sleep") as fake:
        yield fake

@pytest.fixture
def mock_s3():
    '''
    Replaces the S3 bucket.
    '''
    with patch("api_handler.s3") as fake:
        yield fake
 
@pytest.fixture
def mock_get_flight_data():
    '''
    Replaces get_flight_data function for testing the handler.
    '''
    with patch("api_handler.GetRequest") as fake:
        yield fake.return_value.get_flight_data

@pytest.fixture(autouse=True)
def env(monkeypatch):
    '''
    Sets the environment for all tests.
    '''
    monkeypatch.setenv("RAW_BUCKET", "my-raw-bucket")
    monkeypatch.setenv("FLIGHT_API_KEY", "test-key")



# Handler tests
def test_yesterday_date(freeze_time, mock_dates):
    '''
    Testing if yesterday's date string is in the right format
    and the range is exactly one day long.
    '''
    for given, expected in mock_dates:
        freeze_time(given)

        assert api_handler.yesterday_date() == expected, f"given={given.isoformat()}"
 
 
def test_build_key():
    '''
    Testing the S3 key build is proper
    '''
    key = api_handler.build_key("2026-01-01T07:00:00Z", Airport("ABC", "abc land"))
    assert key == "raw/flightaware/airport=ABC/departures_2026-01-01.jsonl.gz"
 
 
def test_writes_flights_to_s3(mock_s3, mock_get_flight_data, mock_airports, mock_flights, 
                              mock_window, mock_sleep):
    '''
    KSAN has flights and is written to S3. KLAX has no flights, so 
    an error is raised after the KSAN flights have been written.
    '''

    ksan, _ = mock_airports

    mock_get_flight_data.side_effect = [mock_flights, []]

    # Error raised because KLAX has no flights
    with pytest.raises(RuntimeError) as error:
        api_handler.handler(mock_window, None, airports=mock_airports)

    expected = (
        f"statusCode: 200, flights empty for {mock_window['start']} -> {mock_window['end']}."
    )
    assert str(error.value) == expected

    # Both airports are called, with a sleep inbetween
    assert mock_get_flight_data.call_count == 2
    mock_sleep.assert_called_once_with(62)

    # KSAN flights are uploaded
    mock_s3.put_object.assert_called_once()
    args = mock_s3.put_object.call_args.kwargs
    assert args["Bucket"] == "my-raw-bucket"
    assert args["Key"] == f"raw/flightaware/airport={ksan.code}/departures_2026-01-01.jsonl.gz"
    assert args["ContentType"] == "application/x-ndjson"
    assert args["ContentEncoding"] == "gzip"

    # Checking all flights were written
    text = gzip.decompress(args["Body"]).decode("utf-8")
    rows = text.split("\n")
    assert len(rows) == len(mock_flights)


def test_handler_return_value(mock_s3, mock_get_flight_data, mock_flights, mock_window,
                              mock_sleep, mock_airports):
    '''
    When every airport has flights, the handler reports one file per airport.
    '''
    mock_get_flight_data.return_value = mock_flights

    result = api_handler.handler(mock_window, None, airports=mock_airports)

    assert result["statusCode"] == 200
    assert result["bucket"] == "my-raw-bucket"
    assert result["files"] == [
        {"airport": a.code,
         "key": f"raw/flightaware/airport={a.code}/departures_2026-01-01.jsonl.gz",
         "record_count": len(mock_flights)}
        for a in mock_airports
    ]
    assert result["window"] == mock_window

 
def test_missing_env(monkeypatch, mock_get_flight_data):
    '''
    Testing if there is no bucket, 
    if bucket but no API key,
    API is never called if poor environment set up.
    '''
    # No bucket
    monkeypatch.delenv("RAW_BUCKET")
    with pytest.raises(RuntimeError) as error:
        api_handler.handler({}, None)

    expected = ("RAW_BUCKET environment variable is not set")

    assert str(error.value) == expected
 
    # Bucket, but no API key
    monkeypatch.setenv("RAW_BUCKET", "my-raw-bucket")
    monkeypatch.delenv("FLIGHT_API_KEY")
    with pytest.raises(RuntimeError) as error2:
        api_handler.handler({}, None)

    expected2 = ("FLIGHT_API_KEY environment variable is not set")

    assert str(error2.value) == expected2
 
    # The API should never be called if setup is wrong
    mock_get_flight_data.assert_not_called()
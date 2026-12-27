import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, UTC
import json

import export_handler
from airports import Airport
from page_base import FrontPage

FROZEN_DATE = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)

# Fixtures
@pytest.fixture(autouse=True)
def env(monkeypatch):
    '''
    Sets the environment for all tests.
    '''
    monkeypatch.setenv("WEB_BUCKET", "my-web-bucket")

@pytest.fixture
def mock_airports():
    return (
        Airport("KSAN", "San Diego"),
        Airport("KLAX", "Los Angeles")
    )

@pytest.fixture
def mock_views():
    return {
        "KSAN": {
            "year_stats": [{"total_hours_wasted": 100, "trips_ny_to_lon": 14,
                            "delayed_flights": 5000}],
            "top_delays_yesterday": [
                {"airline_name": "Delta", "flight_number": "123", "total_delay_secs": 7200},
                {"airline_name": "United", "flight_number": "456", "total_delay_secs": 3600}
            ]
        },
        "KLAX": {
            "year_stats": [{"total_hours_wasted": 100, "trips_ny_to_lon": 14,
                                        "delayed_flights": 5000}]
        }
    }

@pytest.fixture
def freeze_time():
    '''
    Freezes time to 2026/01/02.
    '''
    with patch("export_handler.datetime") as fake_datetime:
        fake_datetime.now.side_effect = lambda tz=None: FROZEN_DATE.astimezone(tz) if tz else FROZEN_DATE
        yield fake_datetime

@pytest.fixture
def mock_exporter():
    '''
    Replaces AthenaExporter.
    '''
    with patch("export_handler.AthenaExporter") as fake_class:
        yield fake_class

@pytest.fixture
def mock_s3():
    '''
    Replaces boto3.client, s3 and Athena get a fake.
    '''
    fake_s3, fake_athena = MagicMock(), MagicMock()
    clients = {"s3": fake_s3, "athena": fake_athena}
    with patch("export_handler.boto3.client", side_effect=lambda service: clients[service]):
        yield fake_s3

@pytest.fixture
def mock_rendered_pages(mock_airports):
    '''
    Different fake HTML for each airport.
    '''
    return {
        airport.code: {
            "index.html": f"<h1>{airport.name} home</h1>",
            "longest_delays.html": f"<h1>{airport.name} delays</h1>",
        }
        for airport in mock_airports
    }

@pytest.fixture
def mock_sites(mock_airports, mock_rendered_pages):
    '''
    Each airport gets it's own mock site. So each airport also gets
    it's own mock rendered pages.
    '''
    sites = {}
    for airport in mock_airports:
        site = MagicMock()
        site.render_all.return_value = mock_rendered_pages[airport.code]
        sites[airport.code] = site

    with patch("export_handler.pages.make_site",
               side_effect=lambda airport: sites[airport.code]):
        yield sites


# Tests
def test_missing_environment(monkeypatch):
    '''
    Tests RuntimeError will be raised if 
    there is no bucket environment.
    '''
    monkeypatch.delenv("WEB_BUCKET")
    with pytest.raises(RuntimeError) as error:
        export_handler.handler({}, None)

    assert str(error.value) == "WEB_BUCKET environment variable is not set"


@pytest.mark.usefixtures("freeze_time")
def test_view_failure(mock_s3, mock_exporter, mock_airports):
    '''
    Test if a view fails nothing gets written to s3 bucket
    '''
    mock_exporter.return_value.fetch_views.side_effect = RuntimeError("Query FAILED")

    with pytest.raises(RuntimeError, match="Query FAILED"):
        export_handler.handler({}, None, airports=mock_airports)

    assert mock_s3.put_object.call_count == 0


@pytest.mark.usefixtures("freeze_time", "mock_sites")
def test_writes_json_s3(mock_s3, mock_airports, mock_exporter, mock_views):
    '''
    Tests that the bucket has the correct objects
    and the return statement is correct.
    '''

    fetch_views = mock_exporter.return_value.fetch_views
    fetch_views.side_effect = lambda views, code: mock_views[code]

    result = export_handler.handler({}, None, airports=mock_airports)

    # Checking exporter was built properly
    mock_exporter.assert_called_once()
    settings = mock_exporter.call_args.kwargs
    assert settings["workgroup"] == "flight-aggregations"
    assert settings["database"] == "flights"

    # Checking document (exctracting for Body in s3)
    json_calls = [c.kwargs for c in mock_s3.put_object.call_args_list
                  if c.kwargs["ContentType"] == "application/json"]
    assert len(json_calls) == len(mock_airports)


    for airport, args in zip(mock_airports, json_calls):
        assert args["Bucket"] == "my-web-bucket"
        assert args["Key"] == f"data/web/airport={airport.code}/2026-01-01.json"

        document = json.loads(args["Body"])
        assert document["data_date"] == "2026-01-01"
        assert document["views"] == mock_views[airport.code]
        assert document["generated_at"] == FROZEN_DATE.isoformat()

    # Checking return value
    assert result == {
        "statusCode": 200,
        "bucket": "my-web-bucket",
        "files":[{"airport": a.code,
             "key": f"data/web/airport={a.code}/2026-01-01.json",
             "record_count": sum(len(rows) for rows in mock_views[a.code].values())}
            for a in mock_airports],
        "date": "2026-01-01"
    }

@pytest.mark.usefixtures("freeze_time")
def test_write_webpage_s3(mock_airports, mock_s3, mock_exporter, mock_views, 
                          mock_sites, mock_rendered_pages):
    '''
    Tests that the bucket has the correct objects
    and the return statement is correct.
    '''

    fetch_views = mock_exporter.return_value.fetch_views
    fetch_views.side_effect = lambda views, code: mock_views[code]

    export_handler.handler({}, None, airports=mock_airports)

    # Every airport's site was rendered once, with that day's document
    for airport in mock_airports:
        render = mock_sites[airport.code].render_all
        render.assert_called_once()
        document = render.call_args.args[0]
        assert document["data_date"] == "2026-01-01"
        assert document["views"] == mock_views[airport.code]

    # Keep only the HTML uploads (the JSON files are tested in test_writes_json_s3)
    page_calls = [c.kwargs for c in mock_s3.put_object.call_args_list
                  if c.kwargs["ContentType"].startswith("text/html")
                  and c.kwargs["Key"] != f"website/{FrontPage.KEY}"]

    # Expected (key, body) pairs, built from mock_airports
    expected = [
        (f"website/{a.folder}/{page_key}", html)
        for a in mock_airports
        for page_key, html in mock_rendered_pages[a.code].items()
    ]
    assert [(c["Key"], c["Body"]) for c in page_calls] == expected

    for args in page_calls:
        assert args["Bucket"] == "my-web-bucket"
        assert args["ContentType"] == "text/html; charset=utf-8"
        assert args["CacheControl"] == "max-age=300"

@pytest.mark.usefixtures("freeze_time", "mock_sites")
def test_write_front_page_s3(mock_airports, mock_s3, mock_exporter, mock_views):
    '''
    Tests the landing page is written once to the website root,
    after every airport's files, linking to each airport.
    '''
    fetch_views = mock_exporter.return_value.fetch_views
    fetch_views.side_effect = lambda views, code: mock_views[code]

    export_handler.handler({}, None, airports=mock_airports)

    calls = [c.kwargs for c in mock_s3.put_object.call_args_list]
    front_calls = [c for c in calls if c["Key"] == f"website/{FrontPage.KEY}"]

    # One landing page is written
    assert len(front_calls) == 1
    assert calls[-1]["Key"] == f"website/{FrontPage.KEY}"

    front = front_calls[0]
    assert front["Bucket"] == "my-web-bucket"
    assert front["ContentType"] == "text/html; charset=utf-8"
    assert front["CacheControl"] == "max-age=300"

    # FrontPage renders yesterday's date
    assert front["Body"] == FrontPage(mock_airports).render("2026-01-01")
    for airport in mock_airports:
        assert f'href="{airport.folder}/index.html"' in front["Body"]
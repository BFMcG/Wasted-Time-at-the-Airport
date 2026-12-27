import pytest
from unittest.mock import MagicMock

import pages
from pages import TimeWastedPage, LongestDelays, AirlineStats, NBSP, NBSP_XL, EX_SPACE
from airports import Airport

WEEK_DATES = ["2026-01-01", "2026-01-02", "2026-01-03"]

DOCUMENT = {
    "data_date": "2026-01-03",
    "generated_at": "2026-01-04",
    "views": {
        "yesterday_stats": [{"days_wasted": 0,
                             "hours_wasted": 2, "minutes_wasted": 1,
                             "secs_wasted": 1, "pct_delayed_yest": 25.0}],
        "month_stats": [{"total_hours_at_gate": 100, "avg_delay_month_secs": 3661}],
        "year_stats": [{"total_hours_wasted": 100, "trips_ny_to_lon": 14,
                        "delayed_flights": 1000}]
    },
}

AIRPORT = Airport("KSAN", "San Diego")

@pytest.fixture
def mock_chart():
    chart = MagicMock()
    chart.to_html.return_value = "<CHART>"
    return chart

# Whole Site
def test_every_page_renders():
    result = pages.make_site(AIRPORT).render_all(DOCUMENT)

    assert 'index.html' in result
    assert 'longest_delays.html' in result
    assert 'airline_stats.html' in result

# Time Wasted Page
def test_plural():
    assert TimeWastedPage.plural(1, "day") == "day"
    assert TimeWastedPage.plural("1", "day") == "day"
    assert TimeWastedPage.plural(0, "day") == "days"
    assert TimeWastedPage.plural(2, "day") == "days"

def test_yesterday_section(mock_chart):
    result = TimeWastedPage(AIRPORT)._yesterday_section(DOCUMENT, mock_chart).to_html()

    assert '<h2 class="section-title">Yesterday...</h2>' in result

    assert f'<span class="stat-value">0</span>{NBSP}days{EX_SPACE}' in result
    assert f'<span class="stat-value">2</span>{NBSP}hours{EX_SPACE}' in result
    assert f'<span class="stat-value">1</span>{NBSP}min{EX_SPACE}' in result
    assert f'<span class="stat-value">1</span>{NBSP}sec{EX_SPACE}' in result

    assert '<span class="stat-value">25%</span> of flights were delayed.' in result

def test_month_section(mock_chart):
    result = TimeWastedPage(AIRPORT)._month_section(DOCUMENT, mock_chart).to_html()

    assert '<h2 class="section-title">This Month...</h2>' in result

    assert '<p class="stat-sentence">Flights were delayed' in result
    assert f'<span class="stat-value">1</span>{NBSP}hr{EX_SPACE}' in result
    assert f'<span class="stat-value">1</span>{NBSP}min{EX_SPACE}' in result
    assert f'<span class="stat-value">1</span>{NBSP}sec{EX_SPACE}' in result

    assert f'<span class="stat-value">100</span> hours were wasted waiting at the gate.' in result

def test_year_section(mock_chart):
    result = TimeWastedPage(AIRPORT)._year_section(DOCUMENT, mock_chart).to_html()

    assert '<h2 class="section-title">This Year...</h2>' in result

    assert '<span class="stat-value">100</span>' in result
    assert 'hours were wasted so far,' in result
    assert '<span class="stat-value">14</span>' in result
    assert f'nonstop flights from New{NBSP_XL}York to London' in result

    assert '<span class="stat-value">1000</span>' in result
    assert f'flights were delayed.' in result

def test_longest_delays():
    result = LongestDelays().body(DOCUMENT)

    assert "<h2>Yesterday (01/03)</h2>" in result
    assert "<h2>This Month (Jan)</h2>" in result
    assert "<h2>*Most Delayed Flights Median (Jan)</h2>" in result
    assert "<h2>*Most Delayed Flights Percentage (Jan)</h2>" in result


def test_airline_stats():
    result = AirlineStats().body(DOCUMENT)

    assert "*Average Flight Delay" in result
    assert "Percentage of Flights Delayed" in result
    assert "Total Flights Departed" in result

def test_make_page():
    home_page = TimeWastedPage(AIRPORT).make_page()
    ld_page = LongestDelays().make_page()
    as_page = AirlineStats().make_page()

    assert home_page.key == 'index.html'
    assert ld_page.key == 'longest_delays.html'
    assert as_page.key == 'airline_stats.html'

def test_make_site_builds():
    site = pages.make_site(AIRPORT)
    assert [p.key for p in site.pages] == ["index.html", "longest_delays.html", "airline_stats.html"]


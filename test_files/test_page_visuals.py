import pytest
from unittest.mock import MagicMock
from page_visuals import (
    get_rows, get_one_row, hr_min_secs, hr_min, short_date, short_month, asset_url,
    StatBlock, Section, LineChart, Column, ImageColumn, Table
    )

DOCUMENT = {
        "data_date": "2026-12-07",
        "views": {
            "flights": [
                {"airline": "Delta", "delay_secs": 90061, "logo": "images/logo/delta.webp"},
                {"airline": "United", "delay_secs": None, "logo": None},
            ],
            "empty": [],
        },
        "generated_at": "2026-12-08"
    }

ROWS = DOCUMENT["views"]["flights"]

BAD_DATES = ["2026/01/01", "26-01-01", "2026-1-1"]

# Mock Functions
@pytest.fixture
def mock_stat():
    stat = MagicMock()
    stat.to_html.return_value = "<STAT>"
    return stat

@pytest.fixture
def mock_chart():
    chart = MagicMock()
    chart.to_html.return_value = "<CHART>"
    return chart

def mock_fmt(value):
    return f"{value} test"

# Helper Functions
def test_get_rows():
    assert get_rows(DOCUMENT["views"], "flights") == ROWS
    assert get_rows(DOCUMENT["views"], "empty") == []

def test_get_one_row():
    assert get_one_row(DOCUMENT["views"], "flights") == {"airline": "Delta", "delay_secs": 90061, 
                                                         "logo": "images/logo/delta.webp"}
    assert get_one_row(DOCUMENT["views"], "empty") == {}

def test_hr_min_secs():
    assert hr_min_secs("3661") == "1h 1m 1s"
    assert hr_min_secs("3599") == "59m 59s"
    assert hr_min_secs("61") == "1m 1s"
    assert hr_min_secs("59") == "59s"
    assert hr_min_secs("0") == "0s"

def test_hr_min():
    assert hr_min("3661") == "1h 1m"
    assert hr_min("60") == "1m"
    assert hr_min("59") == "0m"
    assert hr_min("0") == "0m"

@pytest.mark.parametrize("bad_dates", BAD_DATES)
def test_short_date(bad_dates):
    assert short_date("2026-11-01") == "11/01"
    assert short_date("2026-01-01") == "01/01"

    with pytest.raises(ValueError, match="Invalid date, expecting YYYY-MM-DD"):
        short_date(bad_dates)

    with pytest.raises(TypeError):
        short_date(2026)

@pytest.mark.parametrize("bad_dates", BAD_DATES)
def test_short_month(bad_dates):
    with pytest.raises(ValueError, match="Invalid date, expecting YYYY-MM-DD"):
        short_month(bad_dates)
    
    with pytest.raises(TypeError):
        short_month(2026)
    
    assert short_month("2026-11-01") == "Nov"
    assert short_month("2026-12-01") == "Dec"
    assert short_month("2026-01-01") == "Jan"
    assert short_month("2026-02-01") == "Feb"
    assert short_month("2026-03-01") == "Mar"

def test_asset_url():
    path = "images/logo/delta.webp"
    url = asset_url(path)

    assert url == "../images/logo/delta.webp"

def test_statblock():
    value_1 = 1
    value_2 = 2
    values = [value_1, value_2]
    sentence = f"Value one is {value_1} and value two is {value_2}."

    result = StatBlock(values, sentence).to_html()

    assert f'<div class="stat-block">' in result
    assert f'<p class="stat-sentence">' in result
    assert f'Value one is <span class="stat-value">1</span>' in result
    assert f'and value two is <span class="stat-value">2</span>' in result
    
    error_sentence = f"Value one is {value_1}."

    with pytest.raises(ValueError, match=f"'2' not found in sentence: 'Value one is 1.'"):
        StatBlock(values, error_sentence).to_html()

def test_section(mock_stat, mock_chart):
    result = Section("test title", [mock_stat], mock_chart).to_html()

    assert '<h2 class="section-title">test title</h2>' in result
    assert '<div class="section-stats"><STAT></div>' in result
    assert '<CHART>' in result

    with pytest.raises(ValueError, match="At least one stat must be included"):
        Section("test title", [], mock_chart).to_html()

LINECHART_CASES = [
    pytest.param([
        # left, top = self.PAD, self.PAD       --> 70, 70
        # plot_w = self.width - 2 * self.PAD   --> 510
        # plot_h = self.height - 2 * self.PAD  --> 160

        '<rect class="axis" x="70" y="70" width="510" height="160"/>',
        # x ticks
        '<text class="tick" x="70.0" y="250.0"',
        'text-anchor="middle">01/01</text>',
        '<text class="tick" x="560.0" y="250.0"',
        'text-anchor="middle">01/02</text>',
        # y ticks
        '<text class="tick" x="64" y="74.0" text-anchor="end">12</text>',
        '<text class="tick" x="64" y="234.0" text-anchor="end">0</text>',
        # axis titles
        # x_min = self.width / 2 --> 325
        # x = self.PAD - 10 --> 60
        # y = self.height / 2 --> 150
        '<text class="axis-title" x="325.0" y="275"',
        'text-anchor="middle">test x title</text>',
        '<text class="axis-title" x="60" y="150.0"',
        'transform="rotate(-90 60 150.0)"',
        'text-anchor="middle">test y title</text>',
    ], id="_axes_svg"),

    pytest.param([
        #_coors = _x(0),_y(1) _x(1),_y(2) --> 70,216.7 560,203.3
        # bottom = _y(0) --> 230
        # first_x = _x(0)--> 70
        # last_x = _x(1) --> 560

        '<polygon class="area" points="70.0,216.7 560.0,203.3 560.0,230.0 70.0,230.0"/>'
    ], id="_area_svg"),

    pytest.param([
        '<line class="vline"',
        'x1="70.0"', 'x1="560.0"',
        'y1="216.7"', 'y1="203.3"',
        'x2="70.0" y2="230.0"/>',
        'x2="560.0" y2="230.0"/>',
    ], id="_vlines_svg"),

    pytest.param([
        #_coors = _x(0),_y(1) _x(1),_y(2) --> 70,216.7 560,203.3
        '<polyline class="line" points="70.0,216.7 560.0,203.3"/>',
    ], id="_line_svg"),

    pytest.param([
        # cx, cy = f"{self._x(i):.1f}", f"{self._y(value):.1f}"
        # text = self.fmt(value)
        # aria_text = escape(f"{label}: {text}")

        '<g class="point" tabindex="0" aria-label="01/01: 1 test">',
        '<g class="point" tabindex="0" aria-label="01/02: 2 test">',
        '<circle class="hit" cx="70.0" cy="216.7" r="12"/>',
        '<circle class="hit" cx="560.0" cy="203.3" r="12"/>',
        '<circle class="dot" cx="70.0" cy="216.7" r="4"/>',
        '<circle class="dot" cx="560.0" cy="203.3" r="4"/>',

        # _tip_svg
        '<text class="tip" x="70.0" y="202.7" text-anchor="start">1 test</text>',
        '<text class="tip" x="560.0" y="189.3" text-anchor="end">2 test</text>',
    ], id="_dots_svg"),

    pytest.param([
        '<h2>test title</h2>',
        '<svg viewBox="10 50 580 250"',
        'aria-label="test title">',
    ], id="to_html"),
]

@pytest.mark.parametrize("expected", LINECHART_CASES)
def test_linechart(expected):
    result = LineChart(
        title = "test title",
        labels = ["01/01", "01/02"],
        values = [1, 2],
        above_max_value = 10,
        x_title = "test x title",
        y_title = "test y title",
        value_fmt = mock_fmt,
        width = 650,
        height = 300
    ).to_html()

    for part in expected:
        assert part in result

def test_column():
    result = Column(
        col_name="test col",
        view_col="airline",
        fmt= mock_fmt
    )

    # Column Values
    assert '<td class="align-left">Delta test</td>' == result.cell_html(ROWS[0])
    assert '<td class="align-left">United test</td>' == result.cell_html(ROWS[1])

    # Column Names
    assert '<th class="align-left">test col</th>' == result.col_name_html()

def test_image_column():
    result_delt = ImageColumn(
        col_name="test col",
        view_col="airline",
        image_col = "logo"
    ).cell_html(ROWS[0])

    # image exists
    assert '<td><img class="cell-img" src="../images/logo/delta.webp"' in result_delt
    assert 'alt="Delta" loading="lazy"></td>' in result_delt

    # image doesn't exist
    result_unit = ImageColumn(
        col_name="test col",
        view_col="airline",
        image_col = "logo"
    ).cell_html(ROWS[1])

    assert '<td class="align-left">United</td>' in result_unit


TABLE_CASES = [
    pytest.param([
        '<th class="align-left">airline</th>',
        '<td class="gap" aria-hidden="true"></td>',
        '<th class="align-left">delay</th>'
    ], id = "_table_name_html"),
    pytest.param([
        '\n            <tr><td class="align-left">Delta</td>',
        '<td class="align-left">United</td>',
        '<td class="align-left">90061</td>',
        '<td class="align-left">-</td></tr>'
        ], id = "_body_html"),
    pytest.param([
        '\n        <p class="table-footnote">*test footnote</p>'
        ], id = "_footnote_htnml"),
    pytest.param([
        '<section class="data-table test-css">',
        '<h2>Test Table Name</h2>'
        ], id = "to_html")
    ]

@pytest.mark.parametrize("expected", TABLE_CASES)
def test_table(expected):
    result = Table(
        document=DOCUMENT,
        table_name="Test Table Name",
        columns=(
            Column(col_name="airline", view_col="airline"),
            Column(col_name="delay", view_col="delay_secs", default="-")),
        view_name="flights",
        css_class="test-css",
        footnote="*test footnote"
    ).to_html()

    for part in expected:
        assert part in result





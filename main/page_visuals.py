from html import escape
from functools import cached_property
import re

# Helper Functions
def get_rows(views, name):
    '''
    Returns every row in a view or []
    if missing/empty.
    '''
    return views.get(name) or []


def get_one_row(views, name):
    '''
    Only return first row in a view,
    {} if missing/empty
    '''

    rows = views.get(name) or []
    return rows[0] if rows else {}

def pct(value):
    '''
    99.99 -> "99.99%
    0.0   -> "0.0%"
    '''
    return f"{value}%"


def hr_num(total_secs):
    '''
    122260 -> "33"
    3852   -> "1"
    0      -> "0"
    '''
    hours, _ = divmod(int(total_secs), 3600)
    return str(hours)

def min_num(total_secs):
    '''
    122260 -> "2037"
    3852   -> "64"
    0      -> "0"
    '''
    minutes, _ = divmod(int(total_secs), 60)
    return str(minutes)

def hr_min(total_secs):
    '''
    3852 -> "1h 4m"
    252  -> "4m"
    0    -> "0m"
    '''
    hours, rem = divmod(int(total_secs), 3600)
    minutes, _ = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m"
    return f"0m"

def hr_min_secs(total_secs):
    '''
    3852 -> "1h 4m 12s"
    252  -> "4m 12s"
    0    -> "0s"
    '''
    hours, rem = divmod(int(total_secs), 3600)
    minutes, seconds = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes}m {seconds}s"
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"

def short_date(date):
    '''
    2026-11-01 -> 11/01
    '''

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("Invalid date, expecting YYYY-MM-DD")
    
    _, month, day = date.split("-")

    return f"{month}/{day}"

def short_month(date):

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("Invalid date, expecting YYYY-MM-DD")

    _, month, _ = date.split("-")

    month_map = {
        "01": "Jan",
        "02": "Feb",
        "03": "Mar",
        "04": "Apr",
        "05": "May",
        "06": "Jun",
        "07": "Jul",
        "08": "Aug",
        "09": "Sep",
        "10": "Oct",
        "11": "Nov",
        "12": "Dec"
    }

    return month_map[month]

def asset_url(path):
    '''
    turns a site root path into a path
    that works for multiple airports
    images/logo/delta.webp --> ../images/logo/delta.webp
    '''
    return "../" + path



# Building Classes
class StatBlock:
    '''
    Stats I want to include in each section.
    The stats (values) are then written into the provided sentence.
    '''

    def __init__(self, values, sentence):
        self.values = [str(value) for value in values]
        self.sentence = sentence

    def _sentence_html(self):
        '''
        Finding the value in the written sentence,
        wrapping each found value in a highlighted span for css,
        combining all parts for to_html.
        '''
        parts = []
        pos = 0
        for value in self.values:
            start = self.sentence.find(value, pos)
            if start == -1:
                raise ValueError(f"{value!r} not found in sentence: {self.sentence!r}")
            parts.append(escape(self.sentence[pos:start]))
            parts.append(f'<span class="stat-value">{escape(value)}</span>')
            pos = start + len(value)
        parts.append(escape(self.sentence[pos:]))
        return "".join(parts)

    def to_html(self):
        return (f'<div class="stat-block">'
                f'<p class="stat-sentence">{self._sentence_html()}</p>'
                f'</div>')


class Section:
    '''
    Each Section with stats on the left and graph on the right.
    '''

    def __init__(self, title, stats: list, chart):
        if not stats:
            raise ValueError("At least one stat must be included")
        self.title = title
        self.stats = stats
        self.chart = chart

    def to_html(self):
        stats_html = "".join(stat.to_html() for stat in self.stats)
        return f"""
        <section class="timewasted-section">
          <div class="section-row">
            <div class="section-text">
              <h2 class="section-title">{escape(self.title)}</h2>
              <div class="section-stats">{stats_html}</div>
            </div>
            {self.chart.to_html()}
          </div>
        </section>"""

class LineChart:
    '''
    SVG line/area chart.
    '''
    PAD = 70

    def __init__(self, title, labels, values, above_max_value=0, x_title="", 
                 y_title="", value_fmt=str, axis_fmt=str, width=640, height=290):
        if len(labels) != len(values):
            raise ValueError(f"{len(labels)} labels but {len(values)} values")
        self.title = title
        self.labels = [str(label) for label in labels]
        self.values = [value or 0 for value in values]
        self.above_max_value = above_max_value
        self.x_title = x_title
        self.y_title = y_title
        self.value_fmt = value_fmt
        self.axis_fmt = axis_fmt
        self.width=width
        self.height=height


    @cached_property
    def y_max(self):
        '''
        Top of y axis. Avoids 0 so y doesn't divide by 0.
        '''
        max_v = max(self.values)
        if max_v == 0:
            raise ValueError("Max value is 0.")
        return max(self.values) + self.above_max_value

    def _x(self, i):
        '''
        x position at i-th point
        '''
        usable = self.width - (2 * self.PAD) - 20 #Space at the end
        if len(self.values) == 1:
            return self.PAD + usable / 2
        return self.PAD + i * usable / (len(self.values) - 1)

    def _y(self, value):
        '''
        y position according to the value.
        '''
        usable = self.height - 2 * self.PAD
        return self.height - self.PAD - (value / self.y_max) * usable

    def _coords(self):
        '''
        Where each dot is located.
        '''
        return " ".join(f"{self._x(i):.1f},{self._y(value):.1f}"
                          for i, value in enumerate(self.values))

    def _line_svg(self):
        '''
        Writing html for each line between coordinates.
        '''
        return f'<polyline class="line" points="{self._coords()}"/>'

    def _x_ticks_svg(self):
        '''
        Writing the dates for each point on the x-axis.
        '''
        bottom = self._y(0)
        return "".join(
            f'<text class="tick" x="{self._x(i):.1f}" y="{bottom + 20}" '
            f'text-anchor="middle">{escape(label)}</text>'
            for i, label in enumerate(self.labels)
        )

    def _axis_titles_svg(self):
        '''
        Writing in titles of x and y axis (as a whole).
        '''
        titles = []
        if self.x_title:
            x_mid = self.width / 2
            titles.append(f'<text class="axis-title" x="{x_mid:.1f}" y="{self.height - 25}" '
                       f'text-anchor="middle">{escape(self.x_title)}</text>')
        if self.y_title:
            x = self.PAD - 10
            y = self.height / 2
            titles.append(f'<text class="axis-title" x="{x}" y="{y}" '
                       f'transform="rotate(-90 {x} {y})" ' # Rotate 90 degrees
                       f'text-anchor="middle">{escape(self.y_title)}</text>')
        return "".join(titles)

    def _axes_svg(self):
        left, top = self.PAD, self.PAD
        plot_w = self.width - 2 * self.PAD
        plot_h = self.height - 2 * self.PAD
        return (
            f'<rect class="axis" x="{left}" y="{top}" width="{plot_w}" height="{plot_h}"/>'
            + self._x_ticks_svg()
            + f'<text class="tick" x="{left - 6}" y="{self._y(self.y_max) + 4:.1f}" '
            f'text-anchor="end">{self.axis_fmt(self.y_max)}</text>'
            f'<text class="tick" x="{left - 6}" y="{self._y(0) + 4:.1f}" text-anchor="end">0</text>'
            + self._axis_titles_svg()
        )

    def _area_svg(self):
        bottom = self._y(0)
        first_x = self._x(0)
        last_x = self._x(len(self.values) - 1)

        points = (
            f"{self._coords()} "
            f"{last_x:.1f},{bottom:.1f} {first_x:.1f},{bottom:.1f}"
            )
        return f'<polygon class="area" points="{points}"/>'

    def _vlines_svg(self):
        bottom = self._y(0)
        lines = []
        for i, value in enumerate(self.values):
            x = f"{self._x(i):.1f}"
            lines.append(
                f'<line class="vline" x1="{x}" y1="{self._y(value):.1f}" '
                f'x2="{x}" y2="{bottom:.1f}"/>'
            )
        return "".join(lines)

    def _tip_svg(self, point, x, y, text):
        '''
        Hidden label above each dot, shown when hovered over in using CSS.
        '''
        if point == 0:
            anchor = "start"
        elif point == len(self.values) - 1:
            anchor = "end"
        else:
            anchor = "middle"

        return (f'<text class="tip" x="{x}" y="{float(y) - 14:.1f}" '
                f'text-anchor="{anchor}">{escape(text)}</text>')

    def _dots_svg(self):
        '''
        Writing the html for each dot in the line graph
        '''
        dots = []
        for i, (label, value) in enumerate(zip(self.labels, self.values)):
            x, y = f"{self._x(i):.1f}", f"{self._y(value):.1f}"
            text = self.value_fmt(value)
            aria_text = escape(f"{label}: {text}")
            dots.append(
                f'<g class="point" tabindex="0" aria-label="{aria_text}">'
                f'<circle class="hit" cx="{x}" cy="{y}" r="12"/>'
                f'<circle class="dot" cx="{x}" cy="{y}" r="4"/>'
                f'{self._tip_svg(i, x, y, text)}'
                f'</g>'
            )
        return "".join(dots)

    def to_html(self):
        crop = self.PAD - 20
        if not self.values:
            return (f'<section class="chart"><h2>{escape(self.title)}</h2>'
                    f'<p>No data recorded</p></section>')
        return f"""
        <section class="chart">
          <h2>{escape(self.title)}</h2>
          <svg viewBox="10 {crop} {self.width - self.PAD} {self.height - crop}" role="img"
              aria-label="{escape(self.title)}">
            {self._area_svg()}{self._vlines_svg()}
            {self._axes_svg()}{self._line_svg()}{self._dots_svg()}
          </svg>
        </section>"""


class Column:
    '''
    Builds one column for an eventual Table
    one cell at a time, give desired column name, 
    and the view name to pull from.
    '''

    def __init__(self, col_name, view_col, fmt=str, align="left", default=""):
        self.view_col = view_col
        self.col_name = col_name
        self.fmt = fmt
        self.align = align
        self.default = default

    def _cell(self, tag, html):
        '''
        Creates an html cell for a value in the column, 
        including it's alignment and tag.
        '''
        return f'<{tag} class="align-{self.align}">{html}</{tag}>'

    def col_name_html(self):
        '''
        Creating column name cell.
        '''
        return self._cell("th", escape(self.col_name))

    def cell_html(self, row):
        '''
        Returns this column's cell for one row. 
        NULL values skip formatting.
        '''
        value = row.get(self.view_col)
        if value is None:
            text = self.default
        else:
            text = self.fmt(value)
        return self._cell("td", escape(str(text)))



class ImageColumn(Column):
    def __init__(self, col_name, view_col, image_col, default=""):
        super().__init__(col_name, view_col, default=default)
        self.image_col = image_col

    def cell_html(self, row):
        img = row.get(self.image_col)
        if img is None:
            return super().cell_html(row)


        value = row.get(self.view_col)
        return (f'<td><img class="cell-img" src="{escape(asset_url(img))}" '
                f'alt="{escape(str(value))}" loading="lazy"></td>')

class Table:
    '''
    Creating a table using columns built
    in the Column class.
    '''

    GAP = '<td class="gap" aria-hidden="true"></td>'

    def __init__(self, document, table_name, columns, view_name,
                 css_class="", footnote=""):
        if not columns:
            raise ValueError("No Columns")
        self.table_name = table_name
        self.columns = columns
        self.rows = get_rows(document["views"], view_name)
        self.css_class = css_class
        self.footnote = footnote
        

    def _join_cells(self, cells):
        '''
        Join cells with a gap between each one.
        '''
        return self.GAP.join(cells)

    def _num_cells(self):
        '''
        Number of cells per row including gaps.
        '''
        n = len(self.columns)
        return 2 * n - 1 if n > 0 else 0

    def _table_name_html(self):
        return self._join_cells([col.col_name_html() for col in self.columns])

    def _row_html(self, row):
        cells = self._join_cells([col.cell_html(row) for col in self.columns])
        return f"<tr>{cells}</tr>"

    def _footnote_html(self):
        if not self.footnote:
            return ""
        return f'\n        <p class="table-footnote">{escape(self.footnote)}</p>'

    def _body_html(self):
        if not self.rows:
            return (f'<tr><td colspan="{self._num_cells()}">No data recorded</td></tr>')
        return "\n            ".join(self._row_html(row) for row in self.rows)

    def to_html(self):
        return f"""
      <section class="data-table {self.css_class}">
        <h2>{escape(self.table_name)}</h2>
        <table>
          <thead><tr>{self._table_name_html()}</tr></thead>
          <tbody>
            {self._body_html()}
          </tbody>
        </table>{self._footnote_html()}
      </section>"""

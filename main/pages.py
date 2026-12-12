from html import escape

from page_base import Page, Site
from page_visuals import (
    get_rows, get_one_row, pct, min_num, hr_num, hr_min_secs, hr_min, short_date, short_month,
    StatBlock, Section, LineChart, Column, ImageColumn, Table
)


FULL_LOGOS = {
    'Southwest': "images/logo/southwest.webp",
    'Alaska/Horizon': "images/logo/alaska.webp",
    'SkyWest': "images/logo/skywest.webp",
    'United': "images/logo/united.webp",
    'American': "images/logo/american.webp",
    'Delta': "images/logo/delta.webp",
    'Frontier': "images/logo/frontier.webp",
    'JetBlue': "images/logo/jetblue.webp"
}

NBSP = "\u2060\u2009\u2060"
NBSP_XL = "\u00a0"
EX_SPACE = "\u2002"

# Pages
class HomePage:
    '''
    Creating Home Page.
    '''
    @staticmethod
    def _get_row_total_delay(document, view_title):
        '''
        Returns necissary parameters for DelayCounter from
        the total_delay views. NULLs and missing values
        become 0.
        '''
        row = get_one_row(document["views"], view_title)
        
        days = row.get("days_wasted") or 0
        hours = row.get("hours_wasted") or 0
        minutes = row.get("minutes_wasted") or 0
        seconds = row.get("secs_wasted") or 0

        return days, hours, minutes, seconds
    
    def _airlines_used(self):
        '''
        Text with airlines used at the bottom of 
        the page.
        '''
        images = (
            ("images/full_name/alaska.webp",    "Alaska Airlines"),
            ("images/full_name/american.webp",  "American Airlines"),
            ("images/full_name/delta.webp",     "Delta Air Lines"),
            ("images/full_name/frontier.webp",  "Frontier Airlines"),
            ("images/full_name/jetblue.webp",   "JetBlue"),
            ("images/full_name/skywest.webp",   "SkyWest Airlines"),
            ("images/full_name/southwest.webp", "Southwest Airlines"),
            ("images/full_name/united.webp",    "United Airlines")
        )

        if not images:
            return ""
        fmt_imgs = "".join(
            f'<img src="{escape(src)}" alt="{escape(alt)}" loading="lazy">'
            for src, alt in images
        )
        return (
            '    <section class="airlines">\n'
            '      <h2 class="airline-title">Airlines Tracked</h2>\n'
            f'      <div class="airline-grid">{fmt_imgs}</div>\n'
            '    </section>\n'
        )

    @staticmethod 
    def plural(value, label):
        '''
        If a unit doesn't equal 1 an s is added to the label.
        '''
        if value == 1 or value == "1":
            return label
        else:
            return label + "s"

    def _yesterday_section(self, document, chart):
        row = get_one_row(document["views"], "yesterday_stats")

        days = f"{row.get('days_wasted')}"
        hours = f"{row.get('hours_wasted')}"
        mins = f"{row.get('minutes_wasted')}"
        secs = f"{row.get('secs_wasted')}"
        pct = f"{row.get('pct_delayed_yest'):g}%"

        counter = StatBlock([days, hours, mins, secs], 
                            f"{days}{NBSP}{self.plural(days, 'day')}{EX_SPACE}"
                            f"{hours}{NBSP}{self.plural(hours, 'hour')}{EX_SPACE}" 
                            f"{mins}{NBSP}{self.plural(mins, 'min')}{EX_SPACE}" 
                            f"{secs}{NBSP}{self.plural(secs, 'sec')}{EX_SPACE}"
                            f"were wasted.")
        
        pct_delayed = StatBlock([pct], f"{pct} of flights were delayed.")


        return Section(
            'Yesterday...',
            [counter, pct_delayed], 
            chart
        )

    def _month_section(self, document, chart):
        row = get_one_row(document["views"], "month_stats")
        avg_delay_secs = row.get("avg_delay_month_secs")
        total_hours_at_gate = row.get("total_hours_at_gate")

        hours, rem = divmod(int(avg_delay_secs), 3600)
        minutes, seconds = divmod(rem, 60)

        if hours == 0:
            avg_delay = StatBlock([minutes, seconds],
                                  f"Flights were delayed {minutes}{NBSP}mins{EX_SPACE}"
                                  f"{seconds}{NBSP}secs{EX_SPACE}on average.")
        else:
            avg_delay = StatBlock([hours, minutes, seconds],
                                  f"Flights were delayed "
                                  f"{hours}{NBSP}{self.plural(hours, 'hr')}{EX_SPACE}" 
                                  f"{minutes}{NBSP}{self.plural(minutes, 'min')}{EX_SPACE}"
                                  f"{seconds}{NBSP}{self.plural(seconds, 'sec')}{EX_SPACE}on average.")

        gate_hours = StatBlock([total_hours_at_gate],
                               f"{total_hours_at_gate} hours were wasted "
                               f"waiting at the gate.")

        return Section(
            'This Month...',
            [avg_delay, gate_hours],
            chart
        )

    def _year_section(self, document, chart):
        row = get_one_row(document["views"], "year_stats")
        total_hours = f"{row.get('total_hours_wasted')}"
        trips_ny_to_lon = f"{row.get('trips_ny_to_lon')}"
        delayed_flights = f"{row.get('delayed_flights')}"

        hours_wasted = StatBlock([total_hours, trips_ny_to_lon],
                                 f"{total_hours} hours were wasted so far, "
                                 f"that's {trips_ny_to_lon} nonstop flights from "
                                 f"New{NBSP_XL}York to London.")

        flights_delayed = StatBlock([delayed_flights],
                                    f"{delayed_flights} flights were delayed.")

        return Section(
            'This Year...',
            [hours_wasted, flights_delayed],
            chart
        )

    def body(self, document):
        '''
        Creating html strting to be added to website html.
        '''
        # Line Graphs
        sql_views = ["total_delay_week", "average_delay_week", "num_flights_delayed_week"]

        week_rows = {}
        for title in sql_views:
            week_rows[title] = sorted(get_rows(document["views"], title),
                                key=lambda row: row.get("dt") or "")

        dates = [short_date(row.get("dt")) or "" for row in week_rows["total_delay_week"]]
        delays_secs = [row.get("sum_delay_secs") for row in week_rows["total_delay_week"]]
        delays_avg = [row.get("avg_delay_secs") for row in week_rows["average_delay_week"]]
        delays_num = [row.get("num_flights_delayed") for row in week_rows["num_flights_delayed_week"]]


        time_wasted = LineChart("Time Wasted per Day",
                          labels = dates,
                          values = delays_secs,
                          above_max_value=10000,
                          x_title = "Dates (2026)",
                          y_title = "Hours",
                          value_fmt=hr_min,
                          axis_fmt=hr_num,
                          width=540)

        avg_delay = LineChart("Average Flight Delay per Day",
                          labels = dates,
                          values = delays_avg,
                          above_max_value=100,
                          x_title = "Dates (2026)",
                          y_title = "Minutes",
                          value_fmt=hr_min,
                          axis_fmt=min_num,
                          width=540)

        num_flights_delay = LineChart("Number of Flights Delayed per Day",
                          labels = dates,
                          values = delays_num,
                          above_max_value=5,
                          x_title = "Dates (2026)",
                          y_title = "Flights",
                          width=540)

        sections = (
            self._yesterday_section(document, time_wasted),
            self._month_section(document, avg_delay),
            self._year_section(document, num_flights_delay)
        )

        return (
            '    <div class="home">\n'
            '    <h1 class="site-title">Time Wasted<br>at San Diego Airport</h1>\n'
            + "".join(section.to_html() for section in sections)
            + self._airlines_used()
            + '    </div>\n'
            '    <h2 class="disclaimer">Delay is calculated by combining the *gateway delay and the *runway delay.</h2>\n'
            '    <div class="definitions">\n'
            '      <p class="gate_run"><strong>*gateway delay:</strong> Every second exceeding 10 minutes after the scheduled departure time counts toward the delay.</p>\n'
            '      <p class="gate_run"><strong>*runway delay:</strong> Every second exceeding 20 minutes after the aircraft departs from the gate counts toward the delay.</p>\n'
            '    </div>\n'
            )

    def make_page(self):
        return Page(key="index.html", 
                    title="Home", 
                    nav_label="Home",
                    page_content=self)


class LongestDelays:
    '''
    Creating longest delays webpage.
    '''

    COLUMNS_YEST = (
        ImageColumn(col_name="Airline", view_col="airline_name", images=FULL_LOGOS),
        Column(col_name="Flight", view_col="flight_number"),
        Column(col_name="Delay", view_col="total_delay_secs", fmt=hr_min, default=0)
    )

    COLUMNS_MON = (
        ImageColumn(col_name="Airline", view_col="airline_name", images=FULL_LOGOS),
        Column(col_name="Date", view_col="dt"),
        Column(col_name="Flight #", view_col="flight_number"),
        Column(col_name="Delay", view_col="total_delay_secs", fmt=hr_min, default=0)
    )

    COLUMNS_MED = (
        ImageColumn(col_name="Airline", view_col="airline_name", images=FULL_LOGOS),
        Column(col_name="Flight #", view_col="flight_number"),
        Column(col_name="Departures", view_col="num_of_flights", align="center"),
        Column(col_name="Delay", view_col="median_delay_secs", fmt=hr_min, default=0)
    )

    COLUMNS_PCT = (
        ImageColumn(col_name="Airline", view_col="airline_name", images=FULL_LOGOS),
        Column(col_name="Flight #", view_col="flight_number"),
        Column(col_name="Departures", view_col="num_of_flights", align="center"),
        Column(col_name="% Delayed", view_col="pct_flights_delayed", fmt=pct, default=0)
    )

    

    def body(self, document):
        yesterday = Table(document, 
                          table_name=f"Yesterday ({short_date(document['data_date'])})", 
                          columns=self.COLUMNS_YEST,
                          view_name="top_delays_yesterday", 
                          css_class="highlight-values")
        
        month = Table(document, 
                      table_name=f"This Month ({short_month(document['data_date'])})", 
                      columns=self.COLUMNS_MON,
                      view_name="top_delays_month", 
                      css_class="highlight-values")
        
        flight_med = Table(document, 
                           table_name=f"*Most Delayed Flights Median ({short_month(document['data_date'])})",
                           columns=self.COLUMNS_MED, 
                           view_name="top_delays_flights_med", 
                           css_class="highlight-values", 
                           footnote="*Flights with 5 or more departures "
                                    "(less than 5 at the start of the month).")
        
        flight_pct = Table(document, 
                           table_name=f"*Most Delayed Flights Percentage ({short_month(document['data_date'])})",
                           columns=self.COLUMNS_PCT, 
                           view_name="top_delays_flights_pct", 
                           css_class="highlight-values", 
                           footnote="*Flights with 5 or more departures "
                                    "(less than 5 at the start of the month).")

        return (
            '    <h1 class="site-title">Longest Delays</h1>\n'
            '    <div class="table-row side-by-side">'
            + yesterday.to_html()
            + month.to_html()
            + flight_med.to_html()
            + flight_pct.to_html()
            + "\n    </div>\n"
        )

    def make_page(self):
        return Page(key="longest_delays.html",
                    title="Longest Delays",
                    nav_label="Longest Delays",
                    page_content=self)

class AirlineStats:

    COLUMNS_AVG = (
        ImageColumn(col_name="Airline", view_col="airline_name", images=FULL_LOGOS),
        Column(col_name="Yesterday", view_col="avg_delay_yest", fmt=hr_min_secs),
        Column(col_name="This Month", view_col="avg_delay_month", fmt=hr_min_secs),
        Column(col_name="This Year", view_col="avg_delay_year", fmt=hr_min_secs)
    )

    COLUMNS_PCT = (
        ImageColumn(col_name="Airline", view_col="airline_name", images=FULL_LOGOS),
        Column(col_name="Yesterday", view_col="pct_delayed_yest", fmt=pct),
        Column(col_name="This Month", view_col="pct_delayed_month", fmt=pct),
        Column(col_name="This Year", view_col="pct_delayed_year", fmt=pct)
    )

    COLUMNS_TOT = (
        ImageColumn(col_name="Airline", view_col="airline_name", images=FULL_LOGOS),
        Column(col_name="Yesterday", view_col="num_flights_yest", align="center", default="-"),
        Column(col_name="This Month", view_col="num_flights_month", align="center", default="-"),
        Column(col_name="This Year", view_col="num_flights_year", align="center", default="-")
    )

    def body(self, document):
        avg_table = Table(document, 
                          table_name="*Average Flight Delay", 
                          columns=self.COLUMNS_AVG,
                          view_name="avg_delay_al_all", 
                          css_class="highlight-values",
                          footnote="*Average includes all flights")
        
        pct_table = Table(document, 
                          table_name="Percentage of Flights Delayed", 
                          columns=self.COLUMNS_PCT,
                          view_name="pct_delays_all", 
                          css_class="highlight-values")
        
        total_table = Table(document, 
                            table_name="Total Flights Departed", 
                            columns=self.COLUMNS_TOT, 
                            view_name="total_flights_all", 
                            css_class="highlight-values")

        return (
            '    <h1 class="site-title">Airline Statistics</h1>\n'
            '    <div class="table-row">'
            + avg_table.to_html()
            + pct_table.to_html()
            + total_table.to_html()
            + "\n    </div>\n"
        )

    def make_page(self):
        return Page(key="airline_stats.html",
                    title="Airline Statistics",
                    nav_label="Airline Statistics",
                    page_content=self)


SITE = Site([HomePage(), LongestDelays(), AirlineStats()])
    

        


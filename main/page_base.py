from html import escape
from string import Template

FRONT_PAGE = Template(
        """<!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>Wasted Time at the Airport</title>
      <link rel="preconnect" href="https://fonts.googleapis.com">
      <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
      <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Righteous&display=swap">
      <link rel="stylesheet" href="home.css">
    </head>
    <body>
      <main class="landing">
        <h1 class="landing-title">Wasted Time at <br>the Airport</h1>
        <div class="airport-grid">
    $cards
        </div>
      </main>
      <footer class="site-footer">
        <p>Flight data from FlightAware AeroAPI</p>
        <p>Built by Brendan McGuinness ·
          <a href="https://github.com/BFMcG">GitHub</a> ·
          <a href="https://www.linkedin.com/in/brendan-f-mcg">LinkedIn</a></p>
        <p>Last updated: $data_date</p>
      </footer>
    </body>
    </html>
    """
)

AIRPORT_PAGE = Template(
    """<!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>$title | Time Wasted at $airport_name Airport</title>
      <link rel="preconnect" href="https://fonts.googleapis.com">
      <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
      <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Righteous&family=Lobster&display=swap">
      <link rel="stylesheet" href="style.css">
    </head>
    <body>
      <nav>
        <a class="home-link" href="../index.html">Home</a>
        <div class="nav-links">
          $nav
        </div>
      </nav>
      <main>
    $body
        <p class="footnote">Updated to date: $data_date</p>
      </main>
    </body>
    </html>
    """
)

class FrontPage:
    '''
    Front Page that links to other airports.
    '''
    KEY = "index.html"

    def __init__(self, airports):
        if not airports:
            raise ValueError("Front page needs at least one airport")
        self.airports = airports

    @staticmethod
    def _card(airport):
        return (f'      <a class="airport-card" href="{escape(airport.folder)}/index.html">'
                f'{escape(airport.name)}</a>')

    def render(self, data_date):
        cards = "\n".join(self._card(airport) for airport in self.airports)
        return FRONT_PAGE.substitute(cards=cards, data_date=escape(data_date))

class Page:
    '''
    Base class for every web_page on the website.
    '''

    def __init__(self, key, title, nav_label, page_content):
        self.key = key
        self.title = title
        self.nav_label = nav_label
        self.page_content = page_content

    def nav_html(self, site_pages):
        '''
        Building a navigation bar that will be for every page.
        '''
        links = []
        for page in site_pages:
            active = ' class="active"' if page.key == self.key else ""
            links.append(f'<a href="{page.key}"{active}>{escape(page.nav_label)}</a>')
        return "\n    ".join(links)

    def render(self, document, site_pages, airport):
        '''
        Wraps this page's body in shared layout.
        '''
        return AIRPORT_PAGE.substitute(
            title=escape(self.title),
            airport_name=escape(airport.name),
            nav=self.nav_html(site_pages),
            body=self.page_content.body(document),
            data_date=escape(document["data_date"])
        )

class Site:
    '''
    The pages that make up the website
    '''
    def __init__(self, airport, pages):
        # Something wrong page.key
        self.airport = airport
        self.pages = [page.make_page() for page in pages]

        # Check for duplicates
        keys = [page.key for page in self.pages]
        if len(keys) != len(set(keys)):
            raise ValueError(f"Duplicate page keys: {keys}")
        if len(self.pages) != len(set(keys)):
            raise ValueError(f"Missing key for a page")
        
    def render_all(self, document):
        '''
        Returns {page key: page HTML} for every page.
        '''

        return {page.key: page.render(document, self.pages, self.airport) 
                for page in self.pages}

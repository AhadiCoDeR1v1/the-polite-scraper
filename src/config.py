"""Configuration settings for The Polite Scraper."""

from pathlib import Path

# Target details
BASE_URL = "https://books.toscrape.com/"
START_URL = "https://books.toscrape.com/catalogue/page-1.html"
ROBOTS_URL = "https://books.toscrape.com/robots.txt"

# Politeness parameters
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/AhadiCoDeR1v1/the-polite-scraper)"
REQUEST_TIMEOUT = 10  # Seconds before aborting request
MIN_REQUEST_DELAY = 0.5  # Polite delay in seconds (500 ms minimum)
MAX_RETRIES = 1  # Retry once on 5xx or timeout
BACKOFF_BASE_SECONDS = 1.0

# Scope limits
MAX_CATALOGUE_PAGES = 3
EXPECTED_TOTAL_BOOKS = 60

# Paths
ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"
OUTPUT_DIR = ROOT_DIR / "output"
TESTS_DIR = ROOT_DIR / "tests"
FIXTURES_DIR = TESTS_DIR / "fixtures"

# Output files
BOOKS_JSON_PATH = OUTPUT_DIR / "books.json"
BOOKS_CSV_PATH = OUTPUT_DIR / "books.csv"
ERRORS_JSON_PATH = OUTPUT_DIR / "errors.json"
RUN_REPORT_JSON_PATH = OUTPUT_DIR / "run-report.json"
DASHBOARD_HTML_PATH = OUTPUT_DIR / "dashboard.html"

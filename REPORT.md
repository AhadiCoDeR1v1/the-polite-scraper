# Comprehensive Technical Report: The Polite Scraper Pipeline
**FlyRank Internship · Backend Track · Week 5 · Assignment A9**
**Author / Engineer:** Ahad Iqbal  
**Repository Lane:** Python 3.12 (Requests · BeautifulSoup4 · Pydantic v2 · Pytest)

---

## 1. Executive Summary

This project implements an end-to-end, resilient, and polite web scraping pipeline designed to extract book catalog records from [Books to Scrape](https://books.toscrape.com/). Starting from the first three catalogue pages, the pipeline systematically discovers 60 unique book detail pages, extracts 8 core raw fields with complete provenance receipts, normalizes unstructured strings into strictly typed numerical values, enforces a Pydantic schema, handles unexpected errors and broken links gracefully, and generates an honest telemetry run report.

Beyond the fundamental requirements, the implementation incorporates enterprise-grade capabilities:
1. **Idempotent Dual-Format Persistence**: Structured `output/books.json` and tabular `output/books.csv`.
2. **SHA-256 Change Detection**: Per-record hashing to classify data changes across scraping runs.
3. **HTML Observability Dashboard**: A standalone visual dashboard (`output/dashboard.html`).
4. **Offline Test Suite**: 7 unit tests against saved HTML fixtures verifying price parsing, relative URL resolution, missing descriptions, whitespace handling, and malformed tags without network reliance.
5. **AI Rematch**: Comparative evaluation between hand-crafted modular architecture and a quarantined prompt-generated implementation.

---

## 2. System Architecture & Dataflow

The scraping pipeline follows a decoupled six-stage lifecycle:

```
[Books to Scrape Target]
          │
          ▼
┌─────────────────────────────────────────────────────────┐
│ 1. PoliteFetcher (src/fetcher.py)                       │
│    - Identifying User-Agent                             │
│    - 10s Request Timeout                                │
│    - Rate Limiting (≥ 500ms Delay)                      │
│    - Local Filesystem Cache (`cache/`)                  │
│    - Non-retryable 4xx / Exponential Backoff on 5xx     │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│ 2. CatalogueCrawler (src/crawler.py)                    │
│    - Traverses pagination (`li.next > a`) up to 3 pages │
│    - Resolves relative URLs via `urljoin`               │
│    - Deduplicates 60 canonical book URLs                │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│ 3. HTML Parser (src/parser.py)                          │
│    - Scopes selectors to `article.product_page`         │
│    - Extracts 8 raw fields with UTC timestamp           │
│    - Stores `null` for missing descriptions             │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│ 4. Normalizer & Schema Validator (src/normalizer.py)    │
│    - Strips currency symbols -> `price_gbp` (float)     │
│    - Parses stock counts & in_stock booleans            │
│    - Validates via Pydantic (`ValidatedBookRecord`)     │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│ 5. Storage Manager & Reporters (src/storage.py)         │
│    - Idempotent write to `output/books.json`            │
│    - Export to `output/books.csv`                       │
│    - Logs schema errors to `output/errors.json`         │
│    - Generates `output/run-report.json`                 │
│    - Builds `output/dashboard.html`                     │
└─────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Stage Breakdown & Implementation

### Stage 0: Check Before You Collect (Target Classification)
- **Target Site**: `https://books.toscrape.com/` (a public practice sandbox explicitly designated for web scraping).
- **Robots.txt Analysis**: Direct probe to `https://books.toscrape.com/robots.txt` returned **HTTP 404 Not Found**. A missing `robots.txt` is not an implicit carte blanche; however, the sandbox documentation on the homepage explicitly permits automated collection.
- **Rule of Politeness**: *"I will not reuse this code on another site without checking its rules and terms first."*

### Stage 1: Fetch Once, Cache Once
- **Identifying User-Agent**: Every outgoing request presents `FlyRankInternship-A9/1.0 (+https://github.com/ahadiqbal/the-polite-scraper)`.
- **Local Disk Cache**: First visit stores raw HTML into `cache/catalogue-page-1.html`. Subsequent executions read from disk instantly without sending redundant HTTP packets to the remote server.

### Stage 2: Find All Three Pages (Crawler)
- Discovers catalogue pages dynamically by following `li.next > a` rather than hardcoding static links.
- Converts relative book hrefs (e.g. `a-light-in-the-attic_1000/index.html`) to canonical absolute URLs using Python's standard `urllib.parse.urljoin`.
- Stops strictly after 3 catalogue pages, resulting in **60 unique book URLs**.

### Stage 3: Extract the Raw Records
For every detail page, an 8-key raw dictionary is constructed:
- `title`: Book title extracted from `article.product_page h1`.
- `product_url`: Absolute canonical URL.
- `price_text`: Original currency string (e.g. `"£51.77"`).
- `availability_text`: Normalized text (e.g. `"In stock (22 available)"`).
- `rating_text`: Textual star rating (e.g. `"Three"`).
- `description`: Cleaned paragraph text or `null` if missing (never synthesized).
- `source_page`: Provenance receipt of the discovering catalogue page.
- `fetched_at`: ISO-8601 UTC timestamp.

### Stage 4: Clean It, Check It, Store It
- Converts `"£51.77"` into float `51.77` (`price_gbp`).
- Validates every record against `ValidatedBookRecord` using **Pydantic v2**.
- Ensures **Idempotency**: Running the scraper multiple times guarantees exactly 60 distinct records in `output/books.json` without duplicates or data inflation.

### Stage 5: One Bad Page Must Not Kill the Run
- Encapsulates detail page requests in isolated `try...except` boundaries.
- **Retry Strategy**: Does not retry `404` or `403` client errors; retries `5xx` server errors and connection timeouts once with exponential backoff and `Retry-After` adherence.
- Fault injection test (`--inject-fault`) demonstrates that an unresolvable 404 URL is logged and skipped while all 60 legitimate books are processed and stored.
- Writes telemetry metrics to `output/run-report.json`.

---

## 4. Record Schema & Data Contracts

```python
class ValidatedBookRecord(BaseModel):
    title: str = Field(..., min_length=1, description="Non-empty book title")
    product_url: str = Field(..., description="Canonical HTTPS product URL")
    price_text: str = Field(..., description="Preserved original raw price string")
    price_gbp: float = Field(..., ge=0.0, description="Normalized numeric price in GBP")
    availability_text: str = Field(..., description="Cleaned availability string")
    in_stock: bool = Field(..., description="Boolean flag derived from availability")
    stock_count: Optional[int] = Field(None, ge=0, description="Extracted quantity in stock")
    rating_text: str = Field(..., description="Capitalized text rating (e.g. Three)")
    rating_stars: int = Field(..., ge=1, le=5, description="Normalized integer star rating (1-5)")
    description: Optional[str] = Field(None, description="Cleaned description or null")
    source_page: str = Field(..., description="Catalogue provenance URL")
    fetched_at: str = Field(..., description="ISO 8601 UTC timestamp")
```

---

## 5. Performance & Verification Metrics

| Metric | Measured Value | Notes |
| :--- | :--- | :--- |
| **Catalogue Pages Discovered** | 3 pages | Page 1, Page 2, Page 3 |
| **Book Detail URLs Discovered** | 60 unique books | 20 books per catalogue page |
| **Network Latency (Uncached)** | ~35.0 seconds | Includes 500ms delay between requests |
| **Cache Hit Latency (Cached)** | **1.10 seconds** | Reads 63 pages directly from disk cache |
| **Pydantic Validation Rate** | **100% (60/60)** | 0 invalid records in `errors.json` |
| **Unit Test Suite** | **7 passed in 0.34s** | Offline fixture-based testing |
| **Broken Link Handling** | **1 skipped, 60 saved** | Tested via synthetic fault injection |

---

## 6. Step-by-Step Screenshot Capture Guide

To document each checkpoint with clear terminal screenshots, follow the exact step-by-step commands below in your terminal.

---

### Screenshot 1: Target Classification & Robots Check (Stage 0)
**Step:** Demonstrate the robots.txt check and project initialization.  
**Command to execute:**
```bash
python3 -c "import urllib.request; urllib.request.urlopen('https://books.toscrape.com/robots.txt')"
```
*(Shows `HTTP Error 404: Not Found` confirming the robots result).*

---

### Screenshot 2: Stage 1 Fetch & Cache Verification
**Step:** Run Stage 1 twice to show initial `[FETCH]` followed by `[CACHE HIT]`.  
**Command to execute:**
```bash
python -m src.main --clear-cache --stage 1 && python -m src.main --stage 1
```
*(Shows line 1 downloading and caching, line 2 reading from cache with byte counts).*

---

### Screenshot 3: Stage 2 Three Catalogue Pages Discovery
**Step:** Crawl pagination to discover 3 catalogue pages and 60 unique URLs.  
**Command to execute:**
```bash
python -m src.main --stage 2
```
*(Shows `catalogue_pages=3, discovered=60, unique_urls=60`).*

---

### Screenshot 4: Stage 3 Raw Record & Detail Count
**Step:** Extract full raw 8-field record with provenance.  
**Command to execute:**
```bash
python -m src.main --stage 3
```
*(Shows JSON raw record with title, price_text, source_page, fetched_at and `detail_pages=60`).*

---

### Screenshot 5: Stage 4 Validation & Idempotency Check
**Step:** Validate 60 books with Pydantic and demonstrate rerun idempotency.  
**Command to execute:**
```bash
python -m src.main --stage 4
```
*(Shows `books.json record count: 60`, `All price_gbp are numeric: True`, `Rerun count: 60`).*

---

### Screenshot 6: Stage 5 Fault Resilience & Run Report
**Step:** Inject a synthetic broken 404 URL and verify survival and reporting.  
**Command to execute:**
```bash
python -m src.main --stage 5
```
*(Shows `[PAGE SKIP] Skipping broken page...`, `books.json records = 60`, `failed_pages = 1`, and the JSON report).*

---

### Screenshot 7: Offline Unit Test Suite (Extras)
**Step:** Run pytest against all 7 fixture unit tests.  
**Command to execute:**
```bash
pytest tests/ -v
```
*(Shows all 7 test cases passing green: price normalization, URLs, whitespace, malformed HTML, deduplication).*

---

### Screenshot 8: Observability Dashboard (Extras)
**Step:** Open the generated interactive dashboard in your browser.  
**Command to execute:**
```bash
# On Linux:
xdg-open output/dashboard.html
# Or on macOS:
open output/dashboard.html
# Or open in your favorite web browser directly
```
*(Take a screenshot of the browser window showing summary metric cards, rating distribution bar chart, and searchable data table).*

---

### Screenshot 9: Git Stage Commit History (Stage 6)
**Step:** Verify that all 7+ stage commits are present in clean sequential history.  
**Command to execute:**
```bash
git log --oneline
```
*(Shows the complete sequence of 9 meaningful commits from Stage 0 to Bonus).*

---

## 7. How to Publish to GitHub

Follow these steps to publish your completed repository to GitHub:

1. **Create a New Public Repository on GitHub**:
   - Go to [https://github.com/new](https://github.com/new).
   - Name the repository: `the-polite-scraper` (or your preferred name).
   - Set visibility to **Public**.
   - Do **not** initialize with a README or .gitignore (we already have them).

2. **Add Remote and Push**:
   In your terminal inside the project directory, run:
   ```bash
   git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/the-polite-scraper.git
   git branch -M main
   git push -u origin main
   ```

3. **Verify Submission**:
   - Your public repo will display `README.md`, `requirements.txt`, `src/`, `tests/`, `output/books.json`, `output/books.csv`, `output/run-report.json`, `output/dashboard.html`, and `REPORT.md`.
   - Cached HTML files (`cache/`) are automatically excluded by `.gitignore`.

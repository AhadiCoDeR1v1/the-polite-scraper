# The Polite Scraper (FlyRank W5 · A9)

> **A robust, schema-validated, resilient web scraping pipeline built in Python that extracts 60 books across three catalogue pages from [Books to Scrape](https://books.toscrape.com/), cleans messy HTML into structured data, gracefully survives broken pages without crashing, and generates an honest run report.**

---

## 1. Target Classification

| Dimension | Details |
| :--- | :--- |
| **Target Website** | [Books to Scrape](https://books.toscrape.com/) |
| **Target Purpose** | A dedicated public practice sandbox explicitly created for developers to learn and test web scraping without legal or operational concerns. |
| **Scraping Scope** | The first **3 catalogue pages** only (`page-1.html`, `page-2.html`, `page-3.html`), yielding exactly **60 unique book detail pages**. |
| **Data Collected** | `title`, `product_url`, `price_text`, `price_gbp`, `availability_text`, `in_stock`, `stock_count`, `rating_text`, `rating_stars`, `description`, `source_page`, and `fetched_at`. |
| **Robots.txt Result** | Requested `https://books.toscrape.com/robots.txt`. Result: **HTTP 404 Not Found (no robots file found)**. While a missing `robots.txt` is not an automatic license to scrape, Books to Scrape's homepage explicitly grants permission as an open scraping sandbox. |
| **Polite Rule Statement** | **"I will not reuse this code on another site without checking its rules and terms first."** |

---

## 2. Quickstart: One Copy-Pasteable Run Command

Clone the repository and run the entire pipeline in under 1 minute:

```bash
git clone https://github.com/AhadiCoDeR1v1/the-polite-scraper.git && cd the-polite-scraper && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python -m src.main
```

---

## 3. Technology Lane & Installation

This project is built using the **Python Lane**:
* **Language**: Python 3.10+ (tested on Python 3.12.3)
* **HTTP Client**: `requests` (with session management, custom headers, timeout, backoff retry)
* **HTML Parsing**: `beautifulsoup4` (DOM traversal, targeted CSS selectors)
* **Schema Validation**: `pydantic` v2 (strict type enforcement, field validation, JSON serialization)
* **Testing**: `pytest` (HTML fixture unit tests)

### Step-by-Step Installation
```bash
# 1. Create virtual environment
python3 -m venv .venv

# 2. Activate virtual environment
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

---

## 4. Record Schema

Every scraped record is normalized and validated against the Pydantic schema below before being persisted to `output/books.json`:

```python
class ValidatedBookRecord(BaseModel):
    title: str = Field(..., min_length=1, description="Non-empty book title")
    product_url: str = Field(..., description="Canonical HTTPS product URL")
    price_text: str = Field(..., description="Preserved original raw price string, e.g. £51.77")
    price_gbp: float = Field(..., ge=0.0, description="Normalized numeric price in GBP float, e.g. 51.77")
    availability_text: str = Field(..., description="Cleaned availability string")
    in_stock: bool = Field(..., description="Boolean flag derived from availability")
    stock_count: Optional[int] = Field(None, ge=0, description="Extracted quantity in stock if available")
    rating_text: str = Field(..., description="Capitalized text rating (e.g. Three)")
    rating_stars: int = Field(..., ge=1, le=5, description="Normalized integer star rating (1-5)")
    description: Optional[str] = Field(None, description="Cleaned description text, or null if missing")
    source_page: str = Field(..., description="Catalogue provenance URL where link was discovered")
    fetched_at: str = Field(..., description="ISO 8601 UTC timestamp of fetch")
```

### Sample Validated Output Record (`output/books.json`)
```json
{
  "title": "A Light in the Attic",
  "product_url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
  "price_text": "£51.77",
  "price_gbp": 51.77,
  "availability_text": "In stock (22 available)",
  "in_stock": true,
  "stock_count": 22,
  "rating_text": "Three",
  "rating_stars": 3,
  "description": "It's hard to imagine a world without A Light in the Attic. This now-classic collection of poetry and drawings from Shel Silverstein celebrates its 20th anniversary with this special edition. Silverstein's humorous and creative verse can amuse the dowdiest of readers. Lemon-faced adults and fidgety kids sit still and read these rhythmic words and laugh and smile and love th...",
  "source_page": "https://books.toscrape.com/catalogue/page-1.html",
  "fetched_at": "2026-08-17T18:05:06Z"
}
```

---

## 5. Politeness Rules Followed

1. **Honest Identifying User-Agent**: Every request sends `User-Agent: FlyRankInternship-A9/1.0 (+https://github.com/AhadiCoDeR1v1/the-polite-scraper)` so webmasters can immediately identify the bot and contact the owner.
2. **Polite Request Throttling**: Enforces a minimum **500 ms delay** (`time.sleep(0.5)`) between consecutive live HTTP network requests to avoid overwhelming the server.
3. **Strict Timeout**: Every request is bounded by a **10-second timeout** to ensure the scraper never hangs indefinitely on dead connections.
4. **Local Filesystem Cache**: Downloaded HTML pages are stored in `cache/`. Re-runs read directly from disk (`[CACHE HIT]`), eliminating redundant traffic to the target website during development and testing.
5. **Polite Failure Handling**:
   - **404 Not Found & 403 Forbidden**: Immediately recorded as non-retryable errors without spamming the server.
   - **5xx Server Errors & Timeouts**: Retries at most once using exponential backoff, strictly obeying `Retry-After` headers if provided.

---

## 6. Real Run Evidence (`output/run-report.json`)

```json
{
  "start_time": "2026-08-17T18:08:48Z",
  "end_time": "2026-08-17T18:08:50Z",
  "duration_seconds": 1.29,
  "catalogue_pages_visited": 3,
  "pages_fetched": 63,
  "cache_hits": 63,
  "total_discovered": 60,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 0,
  "failed_urls": []
}
```

> **Browser Cost Justification**:
> The target data is directly embedded in the server-rendered static HTML response sent by the web server; therefore, executing a heavyweight headless browser (like Playwright or Puppeteer) would consume 10–20x more memory and CPU cycles while introducing substantial latency with zero data benefit.

---

## 7. Honest Limitation

* **DOM Layout Dependency**: The parser relies on static CSS selectors (`article.product_page`, `h1`, `p.price_color`, `#product_description ~ p`). If Books to Scrape modifies its HTML layout, class names, or migrates to client-side Single Page Application (SPA) rendering, the selectors must be updated or complemented with dynamic execution tools.

---

## 8. Ethics Note

> **Web Scraping Code of Ethics:**
> 1. **Prioritize Official APIs**: Always inspect for and use an official, documented API when one exists.
> 2. **Respect Access Controls**: Never attempt to bypass authentication walls, paywalls, rate limit blocks, or CAPTCHAs.
> 3. **Collect Only What You Need**: Respect the target's bandwidth and storage by scoping queries to necessary fields and pages only, and cache locally to prevent repetitive fetches.

---

## 9. Bonus Stage: AI vs Me (The Rematch)

In accordance with Stage B of the assignment, the entire scraping specification was described in a standalone prompt (`ai-version/prompt.txt`) and generated in quarantine under `ai-version/scraper_ai.py`.

### The Prompt Used
```text
Write a robust, polite web scraping script in Python using requests, beautifulsoup4, and pydantic to scrape book data from https://books.toscrape.com/.
Requirements: Scrape first 3 catalogue pages (60 books), polite user-agent, 500ms delay, 10s timeout, local cache/ directory, 8 raw fields + normalized price_gbp, Pydantic validation, idempotent books.json output, individual page fault tolerance (skip 404s, retry 5xx), and a run-report.json.
```

### Checkpoint Results Comparison

| Evaluation Metric | Hand-Built Architecture (`src/`) | Quarantined AI Version (`ai-version/`) |
| :--- | :--- | :--- |
| **Unique Books Discovered** | **60 / 60** | **60 / 60** |
| **Idempotent Reruns** | **60 records (0 duplicates)** | **60 records (0 duplicates)** |
| **Fault Tolerance (Injected 404)** | **Pass** (logs 404, 60 good records survive) | **Pass** (logs 404, 60 good records survive) |
| **Architectural Separation** | **7 modular components** (`fetcher`, `crawler`, etc.) | **Monolithic script** (150 lines) |
| **Unit Test Coverage** | **7 automated tests with fixtures** (`pytest`) | **0 tests** |
| **Observability Dashboard** | **Interactive HTML Dashboard (`output/dashboard.html`)** | **None** |
| **Format Exports** | **JSON + CSV + Run Report** | **JSON + Run Report only** |

### Three Concrete Differences & Critical Engineering Review

1. **Architecture & Modularity**: The AI produced a single monolithic script (`scraper_ai.py`). While concise, it couples networking, HTML parsing, business validation, and storage. The hand-built system strictly decouples these into single-responsibility modules (`src/fetcher.py`, `src/crawler.py`, `src/parser.py`, `src/models.py`, `src/storage.py`), making each layer unit-testable in isolation without live network calls.
2. **Predictable Semantic Caching vs Opaque Hashing**: The hand-built scraper derives predictable, human-readable cache filenames (e.g. `catalogue-page-1.html`, `detail-a-light-in-the-attic_1000.html`), making cache inspection and checkpoint verification instant. The AI relied purely on SHA-256 hashes (`ai_cache_1a8f9...html`), obscuring the cache contents.
3. **Deep Field Normalization**: The hand-built scraper cleans whitespace comprehensively across titles and descriptions and extracts structured stock counts (`stock_count: 22`, `in_stock: True`) and star integers (`rating_stars: 3`). The AI version only captured raw strings and a basic float conversion.

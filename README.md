# The Polite Scraper (FlyRank W5 · A9)

A polite, resilient scraping pipeline that extracts 60 books across three catalogue pages from [Books to Scrape](https://books.toscrape.com/), cleans messy HTML into structured, schema-validated JSON records, survives broken pages without crashing, and produces an honest run report.

---

## Stage 0: Target Classification

| Dimension | Details |
| :--- | :--- |
| **Target Website** | [Books to Scrape](https://books.toscrape.com/) |
| **Target Purpose** | A dedicated public practice sandbox explicitly created for developers to learn and test web scraping without legal or operational concerns. |
| **Scraping Scope** | The first **3 catalogue pages** only (`page-1.html`, `page-2.html`, `page-3.html`), yielding exactly **60 unique book detail pages**. |
| **Data Collected** | `title`, `product_url`, `price_text`, `availability_text`, `rating_text`, `description`, `source_page`, and `fetched_at` (plus normalized `price_gbp`). |
| **Robots.txt Result** | Requested `https://books.toscrape.com/robots.txt`. Result: **HTTP 404 Not Found (no robots file found)**. While a missing `robots.txt` is not automatic permission, Books to Scrape's homepage explicitly designates the domain as an open scraping sandbox. |
| **Polite Rule Statement** | **"I will not reuse this code on another site without checking its rules and terms first."** |

---

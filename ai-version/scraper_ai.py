"""Quarantined AI-Generated Scraper Implementation for Bonus Stage B."""

import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from pydantic import BaseModel, Field, ValidationError
import requests

CACHE_DIR = Path("cache")
OUTPUT_DIR = Path("output_ai")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/AhadiCoDeR1v1/the-polite-scraper)"
TIMEOUT = 10
DELAY = 0.5


class ValidatedBook(BaseModel):
    title: str = Field(..., min_length=1)
    product_url: str
    price_text: str
    price_gbp: float = Field(..., ge=0.0)
    availability_text: str
    rating_text: str
    description: Optional[str] = None
    source_page: str
    fetched_at: str


class AIScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.last_fetch = 0.0
        self.cache_hits = 0
        self.network_fetches = 0

    def fetch(self, url: str) -> Optional[str]:
        # Hash URL for cache
        h = hashlib.sha256(url.encode()).hexdigest()[:16]
        cache_file = CACHE_DIR / f"ai_cache_{h}.html"
        if cache_file.exists():
            self.cache_hits += 1
            return cache_file.read_text(encoding="utf-8")

        elapsed = time.time() - self.last_fetch
        if elapsed < DELAY:
            time.sleep(DELAY - elapsed)

        try:
            self.last_fetch = time.time()
            self.network_fetches += 1
            resp = self.session.get(url, timeout=TIMEOUT)
            resp.encoding = "utf-8"
            if resp.status_code == 200:
                cache_file.write_text(resp.text, encoding="utf-8")
                return resp.text
            elif resp.status_code in (403, 404):
                print(f"[AI Fetch Fail] {url} -> {resp.status_code}")
                return None
            elif 500 <= resp.status_code < 600:
                time.sleep(1.0)
                retry_resp = self.session.get(url, timeout=TIMEOUT)
                if retry_resp.status_code == 200:
                    cache_file.write_text(retry_resp.text, encoding="utf-8")
                    return retry_resp.text
                return None
        except Exception as e:
            print(f"[AI Network Error] {url}: {e}")
            return None
        return None

    def crawl_catalogue(self, start_url: str, max_pages: int = 3) -> List[Dict[str, str]]:
        current_url = start_url
        discovered = []
        page = 1
        while current_url and page <= max_pages:
            html = self.fetch(current_url)
            if not html:
                break
            soup = BeautifulSoup(html, "html.parser")
            for a in soup.select("article.product_pod h3 a"):
                href = a.get("href")
                if href:
                    abs_url = urljoin(current_url, href)
                    discovered.append({"url": abs_url, "source": current_url})
            
            next_a = soup.select_one("li.next a")
            if next_a and next_a.get("href"):
                current_url = urljoin(current_url, next_a["href"])
                page += 1
            else:
                break
        return discovered

    def run(self, inject_fault: bool = False):
        start_time = datetime.now(timezone.utc).isoformat()
        t0 = time.time()
        start_url = "https://books.toscrape.com/catalogue/page-1.html"
        items = self.crawl_catalogue(start_url, max_pages=3)
        if inject_fault:
            items.insert(5, {"url": "https://books.toscrape.com/catalogue/fake_999/index.html", "source": start_url})

        valid_books = []
        errors = []
        failed_urls = []
        seen = set()

        for item in items:
            url = item["url"]
            if url in seen:
                continue
            seen.add(url)

            html = self.fetch(url)
            if not html:
                failed_urls.append(url)
                continue

            soup = BeautifulSoup(html, "html.parser")
            art = soup.select_one("article.product_page") or soup
            title = art.select_one("h1").text.strip() if art.select_one("h1") else "Unknown"
            price_el = art.select_one("p.price_color")
            price_text = price_el.text.strip().replace("Â£", "£") if price_el else "£0.00"
            avail_el = art.select_one("p.availability")
            avail_text = " ".join(avail_el.text.split()) if avail_el else "Unknown"
            
            rating_el = art.select_one("p.star-rating")
            rating_text = "None"
            if rating_el and rating_el.get("class"):
                for c in rating_el["class"]:
                    if c != "star-rating":
                        rating_text = c
                        break

            desc_el = art.select_one("#product_description ~ p")
            desc = desc_el.text.strip() if desc_el else None

            # Normalization
            try:
                num_str = re.sub(r"[^\d.]", "", price_text)
                price_gbp = float(num_str) if num_str else 0.0

                record = ValidatedBook(
                    title=title,
                    product_url=url,
                    price_text=price_text,
                    price_gbp=price_gbp,
                    availability_text=avail_text,
                    rating_text=rating_text,
                    description=desc,
                    source_page=item["source"],
                    fetched_at=datetime.now(timezone.utc).isoformat(),
                )
                valid_books.append(record.model_dump())
            except ValidationError as ve:
                errors.append({"url": url, "error": str(ve)})

        # Save output
        (OUTPUT_DIR / "books.json").write_text(json.dumps(valid_books, indent=2), encoding="utf-8")
        if errors:
            (OUTPUT_DIR / "errors.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")

        duration = round(time.time() - t0, 2)
        report = {
            "start_time": start_time,
            "duration_seconds": duration,
            "total_discovered": len(items),
            "valid_records": len(valid_books),
            "failed_pages": len(failed_urls),
            "failed_urls": failed_urls,
        }
        (OUTPUT_DIR / "run-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"[AI Scraper Finished] Valid: {len(valid_books)}, Failed: {len(failed_urls)}, Duration: {duration}s")


if __name__ == "__main__":
    scraper = AIScraper()
    scraper.run(inject_fault=True)

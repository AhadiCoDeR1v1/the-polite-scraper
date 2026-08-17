"""The Polite Scraper - Main Entrypoint & Checkpoints."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from src.config import CACHE_DIR, OUTPUT_DIR, START_URL
from src.crawler import CatalogueCrawler
from src.fetcher import PoliteFetcher
from src.parser import extract_raw_record


def run_stage_1(fetcher: PoliteFetcher) -> None:
    """Stage 1: Fetch catalogue page 1 once, cache it, test cache hit on second run."""
    print("=== Stage 1: Fetch Once, Cache Once ===")
    target_url = START_URL
    result = fetcher.fetch(target_url)
    if result.error or result.status_code != 200:
        print(f"Error fetching {target_url}: {result.error}")
        sys.exit(1)
    
    cached_file = CACHE_DIR / "catalogue-page-1.html"
    print(f"File created in cache: {cached_file.exists()} (Path: {cached_file})")
    print(f"Checkpoint Stage 1 complete. Response size: {result.size_bytes} bytes (from_cache={result.from_cache})")


def run_stage_2(fetcher: PoliteFetcher):
    """Stage 2: Discover three catalogue pages and 60 unique book URLs."""
    print("=== Stage 2: Discover Three Catalogue Pages ===")
    crawler = CatalogueCrawler(fetcher=fetcher, start_url=START_URL, max_pages=3)
    result = crawler.crawl()
    print(f"catalogue_pages={len(result.catalogue_pages_visited)}, discovered={result.discovered_count}, unique_urls={result.unique_urls_count}")
    return result


def run_stage_3(fetcher: PoliteFetcher) -> List[Dict[str, Any]]:
    """Stage 3: Extract raw records from all 60 book detail pages."""
    print("=== Stage 3: Extract Book Details ===")
    crawl_result = CatalogueCrawler(fetcher=fetcher, start_url=START_URL, max_pages=3).crawl()
    raw_records: List[Dict[str, Any]] = []

    for book in crawl_result.discovered_books:
        fetch_res = fetcher.fetch(book.url)
        if fetch_res.status_code == 200 and fetch_res.content:
            raw_rec = extract_raw_record(
                html_content=fetch_res.content,
                product_url=book.url,
                source_page=book.source_page,
            )
            raw_records.append(raw_rec)
        else:
            print(f"[STAGE 3 WARNING] Failed to extract {book.url}: {fetch_res.error}")

    # Checkpoint output
    if raw_records:
        print("\n--- Complete Raw Record Example (Stage 3 Checkpoint) ---")
        print(json.dumps(raw_records[0], indent=2, ensure_ascii=False))
        print("---------------------------------------------------------")

    print(f"detail_pages={len(raw_records)}")
    return raw_records


def main() -> None:
    parser = argparse.ArgumentParser(description="The Polite Scraper - FlyRank Internship W5 A9")
    parser.add_argument("--stage", type=int, choices=[0, 1, 2, 3, 4, 5, 6], help="Run a specific stage checkpoint")
    parser.add_argument("--clear-cache", action="store_true", help="Clear cached HTML pages before running")
    parser.add_argument("--inject-fault", action="store_true", help="Inject a synthetic broken URL to test fault tolerance")
    args = parser.parse_args()

    if args.clear_cache:
        if CACHE_DIR.exists():
            for f in CACHE_DIR.glob("*.html"):
                f.unlink()
            print("[INFO] Cleared cache directory.")

    fetcher = PoliteFetcher()

    if args.stage == 0:
        print("Stage 0: Check Target Classification in README.md and robots.txt check.")
    elif args.stage == 1:
        run_stage_1(fetcher)
    elif args.stage == 2:
        run_stage_2(fetcher)
    elif args.stage == 3:
        run_stage_3(fetcher)
    else:
        run_stage_3(fetcher)


if __name__ == "__main__":
    main()

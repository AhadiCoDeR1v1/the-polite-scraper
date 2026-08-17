"""The Polite Scraper - Main Entrypoint & Comprehensive Pipeline."""

import argparse
from datetime import datetime, timezone
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import (
    BOOKS_CSV_PATH,
    BOOKS_JSON_PATH,
    CACHE_DIR,
    DASHBOARD_HTML_PATH,
    ERRORS_JSON_PATH,
    OUTPUT_DIR,
    RUN_REPORT_JSON_PATH,
    START_URL,
)
from src.crawler import CatalogueCrawler, DiscoveredBook
from src.dashboard import generate_dashboard
from src.fetcher import PoliteFetcher
from src.models import RunReport, ValidatedBookRecord, ValidationErrorRecord
from src.normalizer import normalize_record
from src.parser import extract_raw_record
from src.storage import StorageManager


def run_stage_1(fetcher: PoliteFetcher) -> None:
    """Stage 1 Checkpoint: Fetch catalogue page 1 once, cache it, test cache hit."""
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
    """Stage 2 Checkpoint: Discover three catalogue pages and 60 unique book URLs."""
    print("=== Stage 2: Discover Three Catalogue Pages ===")
    crawler = CatalogueCrawler(fetcher=fetcher, start_url=START_URL, max_pages=3)
    result = crawler.crawl()
    print(f"catalogue_pages={len(result.catalogue_pages_visited)}, discovered={result.discovered_count}, unique_urls={result.unique_urls_count}")
    return result


def run_stage_3(fetcher: PoliteFetcher) -> List[Dict[str, Any]]:
    """Stage 3 Checkpoint: Extract raw records from all 60 book detail pages."""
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

    if raw_records:
        print("\n--- Complete Raw Record Example (Stage 3 Checkpoint) ---")
        print(json.dumps(raw_records[0], indent=2, ensure_ascii=False))
        print("---------------------------------------------------------")

    print(f"detail_pages={len(raw_records)}")
    return raw_records


def run_stage_4(fetcher: PoliteFetcher) -> List[ValidatedBookRecord]:
    """Stage 4 Checkpoint: Normalize, validate with Pydantic, save to output/books.json idempotently."""
    print("=== Stage 4: Validate Normalized Records ===")
    raw_records = run_stage_3(fetcher)
    
    validated_records: List[ValidatedBookRecord] = []
    validation_errors: List[ValidationErrorRecord] = []

    for raw in raw_records:
        valid_rec, err_rec = normalize_record(raw)
        if valid_rec:
            validated_records.append(valid_rec)
        elif err_rec:
            validation_errors.append(err_rec)

    storage = StorageManager(output_dir=OUTPUT_DIR)
    storage.save_books_json(validated_records)
    storage.save_errors_json(validation_errors)

    saved_books = json.loads(BOOKS_JSON_PATH.read_text(encoding="utf-8"))
    count_valid = len(saved_books)
    all_prices_numeric = all(isinstance(b["price_gbp"], (int, float)) for b in saved_books)
    all_urls_https = all(b["product_url"].startswith("https://") for b in saved_books)

    storage.save_books_json(validated_records)
    resaved_books = json.loads(BOOKS_JSON_PATH.read_text(encoding="utf-8"))
    rerun_count = len(resaved_books)

    print(f"\n--- Checkpoint Stage 4 Validation ---")
    print(f"books.json record count: {count_valid} (Expected: 60)")
    print(f"All price_gbp are numeric: {all_prices_numeric}")
    print(f"All product_url start with https://: {all_urls_https}")
    print(f"Rerun count after idempotent write: {rerun_count} (Still exactly 60: {rerun_count == 60})")
    print(f"-------------------------------------")

    return validated_records


def run_pipeline(fetcher: PoliteFetcher, inject_fault: bool = False) -> RunReport:
    """Execute the full end-to-end scraping pipeline with error resilience, reporting, and extras."""
    start_time_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    start_timestamp = time.time()

    print("[PIPELINE] 1. Crawling catalogue (limit: 3 pages)...")
    crawler = CatalogueCrawler(fetcher=fetcher, start_url=START_URL, max_pages=3)
    crawl_result = crawler.crawl()
    book_queue = list(crawl_result.discovered_books)

    if inject_fault:
        synthetic_broken = DiscoveredBook(
            url="https://books.toscrape.com/catalogue/fake-broken-book-404_9999/index.html",
            source_page="https://books.toscrape.com/catalogue/page-1.html",
        )
        book_queue.insert(10, synthetic_broken)
        print(f"[TEST INJECTION] Injected 1 synthetic broken URL: {synthetic_broken.url}")

    print(f"[PIPELINE] 2. Extracting and validating {len(book_queue)} book detail pages...")
    validated_records: List[ValidatedBookRecord] = []
    validation_errors: List[ValidationErrorRecord] = []
    failed_urls: List[str] = []

    for book in book_queue:
        try:
            fetch_res = fetcher.fetch(book.url)
            if fetch_res.status_code != 200 or not fetch_res.content:
                print(f"[PAGE SKIP] Skipping broken page {book.url} (Error: {fetch_res.error})")
                failed_urls.append(book.url)
                continue

            raw_record = extract_raw_record(
                html_content=fetch_res.content,
                product_url=book.url,
                source_page=book.source_page,
            )

            valid_rec, err_rec = normalize_record(raw_record)
            if valid_rec:
                validated_records.append(valid_rec)
            elif err_rec:
                validation_errors.append(err_rec)

        except Exception as exc:
            print(f"[EXCEPTION HANDLED] Failed processing {book.url}: {exc}")
            failed_urls.append(book.url)

    # 3. Storage and Change Detection
    storage = StorageManager(output_dir=OUTPUT_DIR)
    change_stats = storage.compute_change_detection(validated_records)
    print(f"[CHANGE DETECTION (EXTRA)] New: {change_stats['new']}, Changed: {change_stats['changed']}, Unchanged: {change_stats['unchanged']}, Gone: {change_stats['gone']}")

    storage.save_books_json(validated_records)
    storage.save_errors_json(validation_errors)
    storage.save_books_csv(validated_records)

    # 4. Generate Run Report
    end_time_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    duration = round(time.time() - start_timestamp, 2)

    report = RunReport(
        start_time=start_time_iso,
        end_time=end_time_iso,
        duration_seconds=duration,
        catalogue_pages_visited=len(crawl_result.catalogue_pages_visited),
        pages_fetched=fetcher.stats_network_fetches + fetcher.stats_cache_hits,
        cache_hits=fetcher.stats_cache_hits,
        total_discovered=len(book_queue),
        valid_records=len(validated_records),
        invalid_records=len(validation_errors),
        failed_pages=len(failed_urls),
        failed_urls=failed_urls,
    )

    RUN_REPORT_JSON_PATH.write_text(json.dumps(report.model_dump(), indent=2), encoding="utf-8")

    # 5. Generate Standalone HTML Dashboard
    generate_dashboard(
        books_json_path=BOOKS_JSON_PATH,
        report_json_path=RUN_REPORT_JSON_PATH,
        output_path=DASHBOARD_HTML_PATH,
    )

    print("\n==========================================")
    print("      THE POLITE SCRAPER RUN REPORT       ")
    print("==========================================")
    print(json.dumps(report.model_dump(), indent=2))
    print("==========================================\n")

    return report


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
    elif args.stage == 4:
        run_stage_4(fetcher)
    elif args.stage == 5:
        run_pipeline(fetcher, inject_fault=True)
    elif args.stage == 6:
        run_pipeline(fetcher, inject_fault=False)
    else:
        # Default full run
        run_pipeline(fetcher, inject_fault=args.inject_fault)


if __name__ == "__main__":
    main()

"""Catalogue Crawler: crawls pagination up to max_pages and discovers unique book links."""

from dataclasses import dataclass
from typing import Dict, List, Set, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from src.config import MAX_CATALOGUE_PAGES, START_URL
from src.fetcher import PoliteFetcher


@dataclass
class DiscoveredBook:
    url: str
    source_page: str


@dataclass
class CrawlResult:
    catalogue_pages_visited: List[str]
    discovered_books: List[DiscoveredBook]
    unique_urls_count: int
    discovered_count: int


class CatalogueCrawler:
    """Crawls catalogue pages sequentially and extracts book URLs."""

    def __init__(self, fetcher: PoliteFetcher, start_url: str = START_URL, max_pages: int = MAX_CATALOGUE_PAGES):
        self.fetcher = fetcher
        self.start_url = start_url
        self.max_pages = max_pages

    def crawl(self) -> CrawlResult:
        current_url = self.start_url
        catalogue_pages: List[str] = []
        all_discovered: List[DiscoveredBook] = []
        seen_urls: Set[str] = set()
        unique_books: List[DiscoveredBook] = []

        page_number = 1
        while current_url and page_number <= self.max_pages:
            fetch_res = self.fetcher.fetch(current_url)
            if fetch_res.status_code != 200 or not fetch_res.content:
                print(f"[CRAWLER ERROR] Failed to fetch catalogue page {current_url}: {fetch_res.error}")
                break

            catalogue_pages.append(current_url)
            soup = BeautifulSoup(fetch_res.content, "html.parser")

            # Extract all book links from product cards
            product_links = soup.select("article.product_pod h3 a")
            for link in product_links:
                href = link.get("href", "").strip()
                if href:
                    absolute_url = urljoin(current_url, href)
                    item = DiscoveredBook(url=absolute_url, source_page=current_url)
                    all_discovered.append(item)
                    if absolute_url not in seen_urls:
                        seen_urls.add(absolute_url)
                        unique_books.append(item)

            # Find next page link
            next_link = soup.select_one("li.next a")
            if next_link and next_link.get("href"):
                next_href = next_link["href"].strip()
                current_url = urljoin(current_url, next_href)
                page_number += 1
            else:
                break

        return CrawlResult(
            catalogue_pages_visited=catalogue_pages,
            discovered_books=unique_books,
            unique_urls_count=len(unique_books),
            discovered_count=len(all_discovered),
        )

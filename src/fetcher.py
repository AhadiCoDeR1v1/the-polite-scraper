"""Polite HTTP Fetcher with caching, timeouts, User-Agent, and delay."""

import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests

from src.config import CACHE_DIR, MIN_REQUEST_DELAY, REQUEST_TIMEOUT, USER_AGENT


@dataclass
class FetchResult:
    url: str
    status_code: int
    content: str
    size_bytes: int
    from_cache: bool
    error: Optional[str] = None


class PoliteFetcher:
    """A polite HTTP client that respects the target server with caching, delays, and headers."""

    def __init__(self, cache_dir: Path = CACHE_DIR, min_delay: float = MIN_REQUEST_DELAY, user_agent: str = USER_AGENT, timeout: int = REQUEST_TIMEOUT):
        self.cache_dir = Path(cache_dir)
        self.min_delay = min_delay
        self.user_agent = user_agent
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        })
        self._last_request_time: float = 0.0
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _get_cache_path(self, url: str) -> Path:
        """Derive a predictable, clean filesystem cache path for a URL."""
        parsed = urlparse(url)
        path = parsed.path.strip("/")

        # Specific convention for catalogue pages
        match_cat = re.search(r"catalogue/page-(\d+)\.html", path)
        if match_cat:
            return self.cache_dir / f"catalogue-page-{match_cat.group(1)}.html"
        
        if path == "" or path == "index.html":
            return self.cache_dir / "catalogue-page-1.html"

        # Convention for book detail pages
        match_detail = re.search(r"catalogue/([^/]+)/index\.html", path)
        if match_detail:
            slug = match_detail.group(1)
            safe_slug = re.sub(r"[^\w\-]", "_", slug)
            return self.cache_dir / f"detail-{safe_slug}.html"

        # Fallback to sanitized URL hash
        url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        safe_name = re.sub(r"[^\w\-]", "_", path)[:40]
        return self.cache_dir / f"page_{safe_name}_{url_hash}.html"

    def fetch(self, url: str, force_refresh: bool = False) -> FetchResult:
        """Fetch a page either from local cache or via polite HTTP GET."""
        cache_path = self._get_cache_path(url)

        # 1. Check local cache first
        if not force_refresh and cache_path.exists():
            try:
                html_content = cache_path.read_text(encoding="utf-8")
                size = len(html_content.encode("utf-8"))
                print(f"[CACHE HIT] {url} -> {cache_path.name} ({size} bytes)")
                return FetchResult(
                    url=url,
                    status_code=200,
                    content=html_content,
                    size_bytes=size,
                    from_cache=True,
                )
            except Exception as e:
                print(f"[CACHE READ ERROR] {url}: {e}")

        # 2. Enforce polite delay between network requests
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self.min_delay:
            time.sleep(self.min_delay - elapsed)

        # 3. Perform network fetch
        try:
            self._last_request_time = time.time()
            response = self.session.get(url, timeout=self.timeout)
            response.encoding = "utf-8"  # Ensure proper UTF-8 decoding for currency symbols (£)
            size = len(response.content)

            # Check status code
            if response.status_code != 200:
                print(f"[FETCH FAILED] {url} (HTTP status: {response.status_code})")
                return FetchResult(
                    url=url,
                    status_code=response.status_code,
                    content="",
                    size_bytes=size,
                    from_cache=False,
                    error=f"HTTP {response.status_code}",
                )

            # 4. Save to cache
            html_text = response.text
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(html_text, encoding="utf-8")
            print(f"[FETCH] {url} (Status 200, {size} bytes) -> cached to {cache_path.name}")

            return FetchResult(
                url=url,
                status_code=200,
                content=html_text,
                size_bytes=size,
                from_cache=False,
            )

        except requests.exceptions.Timeout:
            print(f"[TIMEOUT] Request to {url} timed out after {self.timeout}s")
            return FetchResult(
                url=url,
                status_code=0,
                content="",
                size_bytes=0,
                from_cache=False,
                error=f"Timeout after {self.timeout}s",
            )
        except requests.exceptions.RequestException as e:
            print(f"[NETWORK ERROR] Failed to fetch {url}: {e}")
            return FetchResult(
                url=url,
                status_code=0,
                content="",
                size_bytes=0,
                from_cache=False,
                error=str(e),
            )

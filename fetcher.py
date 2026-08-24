"""
The fetch layer: one place responsible for talking to the network.

Responsibilities:
- Identify ourselves honestly (User-Agent).
- Never fetch a URL robots.txt disallows.
- Rate-limit with jitter (not a fixed interval).
- Retry transient failures with exponential backoff; give up cleanly on
  persistent 4xx (those mean "stop asking," not "try again").
- Log every request's outcome so a run is auditable after the fact.
"""

import logging
import random
import time

import requests

from config import ScraperConfig
from robots import RobotsChecker

logger = logging.getLogger("book_scraper.fetcher")


class FetchError(Exception):
    """Raised when a URL could not be fetched after retries, or is disallowed."""


import os
import re
from urllib.parse import urlparse

class PoliteFetcher:
    def __init__(self, cfg: ScraperConfig, robots: RobotsChecker):
        self.cfg = cfg
        self.robots = robots
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": cfg.user_agent})
        self._last_request_time: float | None = None
        self.cache_hits = 0
        self.network_fetches = 0

    def get_cache_path(self, url: str) -> str:
        os.makedirs(self.cfg.cache_dir, exist_ok=True)
        # Match listing pages (e.g., https://books.toscrape.com/catalogue/page-1.html)
        match = re.search(r"catalogue/page-(\d+)\.html", url)
        if match:
            return os.path.join(self.cfg.cache_dir, f"catalogue-page-{match.group(1)}.html")
        # Match detail pages (e.g., https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html)
        parts = urlparse(url).path.strip("/").split("/")
        if len(parts) >= 2 and parts[-2] != "catalogue":
            slug = parts[-2]
            return os.path.join(self.cfg.cache_dir, f"detail-{slug}.html")
        # Fallback
        safe_name = re.sub(r"[^\w\-]", "_", url)
        return os.path.join(self.cfg.cache_dir, f"{safe_name}.html")

    def _sleep_for_rate_limit(self) -> None:
        delay = random.uniform(self.cfg.min_delay_seconds, self.cfg.max_delay_seconds)
        declared = self.robots.crawl_delay()
        if declared is not None:
            delay = max(delay, declared)

        if self._last_request_time is not None:
            elapsed = time.monotonic() - self._last_request_time
            remaining = delay - elapsed
            if remaining > 0:
                time.sleep(remaining)
        self._last_request_time = time.monotonic()

    def get(self, url: str) -> requests.Response:
        # Check cache first
        cache_path = self.get_cache_path(url)
        if os.path.exists(cache_path):
            with open(cache_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.cache_hits += 1
            print(f"CACHE HIT: {url} ({len(content.encode('utf-8'))} bytes)")
            # Return a mock response object
            class MockResponse:
                def __init__(self, text, status_code):
                    self.text = text
                    self.status_code = status_code
                    self.content = text.encode("utf-8")
            return MockResponse(content, 200)

        # Respect robots.txt (unless it is in the cache already)
        if not self.robots.can_fetch(url):
            logger.warning("Blocked by robots.txt, skipping: %s", url)
            raise FetchError(f"robots.txt disallows fetching {url}")

        last_exc: Exception | None = None
        for attempt in range(self.cfg.max_retries + 1):
            self._sleep_for_rate_limit()
            try:
                print(f"FETCH: {url}")
                resp = self.session.get(url, timeout=self.cfg.request_timeout_seconds)
            except requests.RequestException as exc:
                last_exc = exc
                logger.warning(
                    "Request error on attempt %d/%d for %s: %s",
                    attempt + 1, self.cfg.max_retries + 1, url, exc,
                )
            else:
                if resp.status_code == 200:
                    resp.encoding = "utf-8"  # Force UTF-8 decoding
                    self.network_fetches += 1
                    logger.info("GET %s -> 200 (%d bytes)", url, len(resp.content))
                    # Write to cache
                    with open(cache_path, "w", encoding="utf-8") as f:
                        f.write(resp.text)
                    return resp
                if resp.status_code == 404:
                    logger.info("GET %s -> 404 (treated as end-of-pagination / missing)", url)
                    raise FetchError(f"404 Not Found: {url}")
                if resp.status_code == 429 or 500 <= resp.status_code < 600:
                    # Retryable: rate-limited or server-side trouble.
                    last_exc = FetchError(f"{resp.status_code} for {url}")
                    logger.warning(
                        "GET %s -> %d (retryable), attempt %d/%d",
                        url, resp.status_code, attempt + 1, self.cfg.max_retries + 1,
                    )
                else:
                    # Other 4xx: retrying won't help.
                    logger.error("GET %s -> %d (non-retryable)", url, resp.status_code)
                    raise FetchError(f"{resp.status_code} for {url}")

            if attempt < self.cfg.max_retries:
                backoff = self.cfg.backoff_base_seconds * (2 ** attempt)
                backoff += random.uniform(0, 0.5)  # jitter
                logger.info("Backing off %.1fs before retry...", backoff)
                time.sleep(backoff)

        raise FetchError(f"Exhausted retries for {url}") from last_exc


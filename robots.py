"""
robots.txt compliance.

Before a single page is fetched, we ask the site's own rules whether we're
allowed to be there. This is the single most important "am I behaving like
a bot the owner would allow" check — it costs one HTTP request and it's
non-negotiable.

books.toscrape.com currently serves no robots.txt (404), which by
convention means "no crawl restrictions declared." We still treat that
404 explicitly rather than assuming — a network error and "no file, no
restrictions" are different situations and should be logged differently.
"""

import logging
import urllib.robotparser
from urllib.parse import urljoin

import requests

logger = logging.getLogger("book_scraper.robots")


class RobotsChecker:
    def __init__(self, base_url: str, user_agent: str, timeout: float = 10.0):
        self.base_url = base_url
        self.user_agent = user_agent
        self.robots_url = urljoin(base_url, "/robots.txt")
        self.parser = urllib.robotparser.RobotFileParser()
        self._loaded = False
        self._no_robots_file = False
        self._timeout = timeout

    def load(self) -> None:
        """Fetch and parse robots.txt. Safe to call once at startup."""
        try:
            resp = requests.get(
                self.robots_url,
                headers={"User-Agent": self.user_agent},
                timeout=self._timeout,
            )
            if resp.status_code == 404:
                # No robots.txt published -> no declared restrictions.
                logger.info(
                    "No robots.txt found at %s (404) — proceeding with no "
                    "site-declared restrictions, but keeping rate limits.",
                    self.robots_url,
                )
                self._no_robots_file = True
                self._loaded = True
                return
            resp.raise_for_status()
            self.parser.parse(resp.text.splitlines())
            self._loaded = True
            logger.info("Loaded robots.txt from %s", self.robots_url)
        except requests.RequestException as exc:
            # Fail closed: if we can't confirm we're allowed, don't crawl.
            logger.error("Could not fetch robots.txt (%s): %s", self.robots_url, exc)
            raise RuntimeError(
                f"Unable to verify robots.txt at {self.robots_url}; "
                "refusing to crawl until this is confirmed."
            ) from exc

    def can_fetch(self, url: str) -> bool:
        if not self._loaded:
            raise RuntimeError("RobotsChecker.load() must be called before can_fetch().")
        if self._no_robots_file:
            return True
        return self.parser.can_fetch(self.user_agent, url)

    def crawl_delay(self) -> float | None:
        """Return a site-declared Crawl-delay for our UA, if any."""
        if self._no_robots_file or not self._loaded:
            return None
        try:
            return self.parser.crawl_delay(self.user_agent)
        except Exception:
            return None

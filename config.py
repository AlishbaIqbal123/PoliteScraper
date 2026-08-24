"""
Configuration for the Books to Scrape scraper.

Everything that makes this a "polite" scraper lives here so it's easy to
audit at a glance: who we say we are, how fast we go, and how we behave
when things fail.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScraperConfig:
    # --- Identity -----------------------------------------------------
    # A real scraper should identify itself honestly: a descriptive UA
    # string plus a contact point. Sites that want to reach out to a bot
    # operator (e.g. "please slow down" or "please stop") need a way to.
    user_agent: str = (
        "BookScraperWorkshop/1.0 "
        "(+https://example.com/bot-info; contact=you@example.com)"
    )

    # --- Target ---------------------------------------------------------
    base_url: str = "https://books.toscrape.com/"
    catalogue_url_tmpl: str = "https://books.toscrape.com/catalogue/page-{page}.html"

    # --- Politeness / rate limiting --------------------------------------
    min_delay_seconds: float = 1.0     # floor delay between requests
    max_delay_seconds: float = 2.5     # jitter ceiling, avoids a robotic
                                        # fixed-interval fingerprint
    max_retries: int = 3
    backoff_base_seconds: float = 2.0  # exponential backoff: base * 2**attempt
    request_timeout_seconds: float = 15.0

    # --- Crawl scope ------------------------------------------------------
    max_pages: int = 3                 # cap for this exercise; site has 50
    catalogue_start_url: str = "https://books.toscrape.com/catalogue/page-1.html"

    # --- Output & Cache ---------------------------------------------------
    output_dir: str = "output"
    cache_dir: str = "cache"
    log_dir: str = "logs"


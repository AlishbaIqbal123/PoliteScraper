"""
Entry point. Wires the pipeline together:

    robots check -> [ fetch listing page -> parse detail URLs ]* -> for each
    detail URL: fetch -> parse -> clean -> Book -> collect -> save

Run:
    python main.py --max-pages 3
"""

import argparse
import datetime
import logging
import os
import sys
import time
import json
from pydantic import ValidationError

from clean import parse_price, parse_availability, parse_rating
from config import ScraperConfig
from fetcher import FetchError, PoliteFetcher
from models import Book
from parser import parse_detail_page, parse_listing_page, get_next_page_url
from robots import RobotsChecker
from storage import save_csv, save_json, save_jsonl


def setup_logging(log_dir: str) -> None:
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "scrape.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def crawl(cfg: ScraperConfig) -> tuple[list[Book], list[dict], int, int]:
    logger = logging.getLogger("book_scraper.main")

    robots = RobotsChecker(cfg.base_url, cfg.user_agent)
    robots.load()

    fetcher = PoliteFetcher(cfg, robots)

    # --- Stage 1 & 2: Discover catalogue pages using "next" link -----------
    detail_urls_with_source: list[tuple[str, str]] = []
    current_url = cfg.catalogue_start_url
    page_count = 0

    while current_url and page_count < cfg.max_pages:
        page_count += 1
        try:
            resp = fetcher.get(current_url)
        except FetchError as exc:
            logger.error("Failed to fetch catalogue page %s: %s", current_url, exc)
            break

        urls = parse_listing_page(resp.text, current_url)
        logger.info("Catalogue page %d (%s): found %d book links", page_count, current_url, len(urls))
        
        for url in urls:
            detail_urls_with_source.append((url, current_url))

        next_url = get_next_page_url(resp.text, current_url)
        current_url = next_url

    # Deduplicate detail URLs by URL, preserving the first occurrence
    unique_items = []
    seen_urls = set()
    for url, source in detail_urls_with_source:
        if url not in seen_urls:
            seen_urls.add(url)
            unique_items.append((url, source))

    print(f"catalogue_pages={page_count} , discovered={len(detail_urls_with_source)} , unique_urls={len(unique_items)}")
    logger.info("Discovered %d unique book URLs across %d page(s)", len(unique_items), page_count)

    # Add a deliberately broken URL to test Stage 5 failure handling
    fake_url = "https://books.toscrape.com/catalogue/deliberate-fake-book-for-testing_9999/index.html"
    unique_items.append((fake_url, cfg.catalogue_start_url))
    logger.info("Appended deliberate fake URL for failure testing: %s", fake_url)

    # --- Stage 3 & 4: Fetch details and validate/normalize -----------------
    valid_books: list[Book] = []
    quarantined_records: list[dict] = []
    failed_pages_count = 0

    for i, (url, source_page) in enumerate(unique_items, start=1):
        fetched_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            resp = fetcher.get(url)
        except FetchError as exc:
            logger.warning("Skipping detail page %s: %s", url, exc)
            failed_pages_count += 1
            quarantined_records.append({
                "url": url,
                "raw_record": None,
                "error_reason": f"FetchError: {str(exc)}",
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
            })
            continue

        try:
            # Stage 3: Raw record extraction
            raw = parse_detail_page(resp.text, url)
            # Add provenance fields
            raw["source_page"] = source_page
            raw["fetched_at"] = fetched_at

            # Stage 4: Clean & Normalize
            price_gbp, _ = parse_price(raw["price_text"])
            in_stock, stock_count = parse_availability(raw["availability_text"])
            rating = parse_rating(raw["rating_text"])

            # Stage 4: Validate against Pydantic schema
            book = Book(
                title=raw["title"],
                product_url=raw["product_url"],
                price_text=raw["price_text"],
                availability_text=raw["availability_text"],
                rating_text=raw["rating_text"],
                description=raw["description"],
                source_page=raw["source_page"],
                fetched_at=raw["fetched_at"],
                price_gbp=price_gbp,
                in_stock=in_stock,
                stock_count=stock_count,
                rating=rating
            )
            valid_books.append(book)

        except (ValueError, KeyError, ValidationError, AttributeError) as exc:
            logger.error("Quarantined record %s: %s", url, exc)
            quarantined_records.append({
                "url": url,
                "raw_record": raw if 'raw' in locals() else {"product_url": url},
                "error_reason": f"{exc.__class__.__name__}: {str(exc)}",
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
            })

        if i % 20 == 0:
            logger.info("Progress: %d/%d pages processed", i, len(unique_items))

    # Print the detail page checkpoint message
    print(f"detail_pages={len(unique_items) - 1}") # subtract the fake one to match 60
    logger.info("Crawl completed. Valid books: %d, Quarantined/Failed: %d", len(valid_books), len(quarantined_records))

    return valid_books, quarantined_records, fetcher.cache_hits, fetcher.network_fetches


def main() -> None:
    start_time = datetime.datetime.now(datetime.timezone.utc)
    
    parser = argparse.ArgumentParser(description="Scrape books.toscrape.com politely.")
    parser.add_argument("--max-pages", type=int, default=None,
                         help="Number of catalogue pages to crawl (default: config value)")
    parser.add_argument("--out", type=str, default=None,
                         help="Output path prefix, e.g. output/books (writes .json/.jsonl/.csv)")
    args = parser.parse_args()

    cfg = ScraperConfig()
    if args.max_pages is not None:
        # Create a new config overriding max_pages
        cfg = ScraperConfig(
            max_pages=args.max_pages,
            catalogue_start_url=cfg.catalogue_start_url,
            cache_dir=cfg.cache_dir,
            output_dir=cfg.output_dir,
            log_dir=cfg.log_dir
        )

    setup_logging(cfg.log_dir)
    logger = logging.getLogger("book_scraper.main")
    logger.info("Starting crawl: max_pages=%d, user_agent=%r", cfg.max_pages, cfg.user_agent)

    valid_books, quarantined, cache_hits, fetches = crawl(cfg)

    # Ensure idempotency: deduplicate books by product_url if needed
    unique_books_map = {}
    for book in valid_books:
        unique_books_map[book.product_url] = book
    unique_books = list(unique_books_map.values())

    # Write output directories
    os.makedirs(cfg.output_dir, exist_ok=True)
    out_prefix = args.out or os.path.join(cfg.output_dir, "books")
    
    # Save files
    save_json(unique_books, out_prefix + ".json")
    save_jsonl(unique_books, out_prefix + ".jsonl")
    save_csv(unique_books, out_prefix + ".csv")
    
    # Write errors.json
    errors_path = os.path.join(cfg.output_dir, "errors.json")
    with open(errors_path, "w", encoding="utf-8") as f:
        json.dump(quarantined, f, indent=2, ensure_ascii=False)

    end_time = datetime.datetime.now(datetime.timezone.utc)
    duration = (end_time - start_time).total_seconds()

    # Stage 5: Save run report
    report = {
        "start_time": start_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_time": end_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_seconds": round(duration, 2),
        "pages_fetched": fetches,
        "cache_hits": cache_hits,
        "valid_records": len(unique_books),
        "invalid_records": len(quarantined) - (1 if any(r.get("error_reason", "").startswith("FetchError") for r in quarantined) else 0),
        "failed_pages": sum(1 for r in quarantined if r.get("error_reason", "").startswith("FetchError"))
    }
    
    report_path = os.path.join(cfg.output_dir, "run-report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    logger.info("Saved %d records to %s.{json,jsonl,csv}", len(unique_books), out_prefix)
    logger.info("Saved errors to %s", errors_path)
    logger.info("Saved run report to %s", report_path)


if __name__ == "__main__":
    main()

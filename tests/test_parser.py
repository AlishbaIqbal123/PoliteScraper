"""
Offline tests: no network required. Run with:
    python -m tests.test_parser
(from the workspace root)

These validate the extract+clean logic against saved fixture HTML and various
edge cases.
"""

import os
import sys
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from pydantic import ValidationError

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clean import parse_price, parse_availability, parse_rating
from parser import parse_detail_page, parse_listing_page, get_next_page_url
from models import Book

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def read_fixture(name: str) -> str:
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return f.read()


# 1. Price normalization test
def test_price_normalization():
    # Valid prices
    assert parse_price("£51.77") == (51.77, "GBP")
    assert parse_price("€12.34") == (12.34, "EUR")
    assert parse_price("$9.99") == (9.99, "USD")
    
    # Missing currency symbol or malformed should raise ValueError
    try:
        parse_price("51.77")
        assert False, "Should raise ValueError for missing currency symbol"
    except ValueError:
        pass
        
    try:
        parse_price("")
        assert False, "Should raise ValueError for empty price"
    except ValueError:
        pass
    print("PASS: price normalization tests")


# 2. Relative to absolute URL conversion test
def test_relative_to_absolute_urls():
    base_url = "https://books.toscrape.com/catalogue/page-1.html"
    rel_url = "a-light-in-the-attic_1000/index.html"
    abs_url = urljoin(base_url, rel_url)
    assert abs_url == "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"
    
    # Test up directory
    rel_url_2 = "../a-light-in-the-attic_1000/index.html"
    abs_url_2 = urljoin(base_url, rel_url_2)
    assert abs_url_2 == "https://books.toscrape.com/a-light-in-the-attic_1000/index.html"
    print("PASS: relative to absolute URL tests")


# 3. Missing description test
def test_missing_description():
    html_without_description = """
    <!DOCTYPE html>
    <html>
    <body>
      <div class="product_main">
        <h1>Fake Book</h1>
        <p class="price_color">£10.00</p>
        <p class="availability">In stock</p>
        <p class="star-rating Three"></p>
      </div>
      <!-- No #product_description or description paragraph -->
    </body>
    </html>
    """
    data = parse_detail_page(html_without_description, "https://books.toscrape.com/catalogue/fake-book/index.html")
    assert data["description"] is None
    print("PASS: missing description test")


# 4. Duplicate URLs test
def test_duplicate_urls_deduplication():
    urls = [
        "https://books.toscrape.com/catalogue/book-1.html",
        "https://books.toscrape.com/catalogue/book-2.html",
        "https://books.toscrape.com/catalogue/book-1.html",
    ]
    unique_urls = list(dict.fromkeys(urls))
    assert len(unique_urls) == 2
    assert unique_urls == [
        "https://books.toscrape.com/catalogue/book-1.html",
        "https://books.toscrape.com/catalogue/book-2.html",
    ]
    print("PASS: duplicate URLs deduplication tests")


# 5. One malformed fixture validation test
def test_malformed_fixture():
    # Price is missing completely
    malformed_html = """
    <!DOCTYPE html>
    <html>
    <body>
      <div class="product_main">
        <h1>Malformed Book</h1>
        <!-- price_color is missing -->
        <p class="availability">In stock</p>
        <p class="star-rating Three"></p>
      </div>
      <div id="product_description"></div>
      <p>A description.</p>
    </body>
    </html>
    """
    raw = parse_detail_page(malformed_html, "https://books.toscrape.com/catalogue/malformed/index.html")
    
    # Try to validate and expect validation / parsing error
    try:
        price_gbp, _ = parse_price(raw["price_text"])
        in_stock, stock_count = parse_availability(raw["availability_text"])
        rating = parse_rating(raw["rating_text"])
        
        Book(
            title=raw["title"],
            product_url=raw["product_url"],
            price_text=raw["price_text"],
            availability_text=raw["availability_text"],
            rating_text=raw["rating_text"],
            description=raw["description"],
            source_page="https://books.toscrape.com/catalogue/page-1.html",
            fetched_at="2026-08-24T20:00:00Z",
            price_gbp=price_gbp,
            in_stock=in_stock,
            stock_count=stock_count,
            rating=rating
        )
        assert False, "Should raise exception for malformed record"
    except (ValueError, ValidationError):
        pass
    print("PASS: malformed fixture handling tests")


if __name__ == "__main__":
    test_price_normalization()
    test_relative_to_absolute_urls()
    test_missing_description()
    test_duplicate_urls_deduplication()
    test_malformed_fixture()
    print("\nAll offline tests passed.")

"""
Extraction layer: turns raw HTML into raw (uncleaned) field strings.

Deliberately dumb — no unit conversion, no type coercion, no interpretation.
That all happens in clean.py. Keeping this split means a change in site
markup only touches this file, and a change in how we want data typed only
touches clean.py.
"""

from urllib.parse import urljoin
from bs4 import BeautifulSoup
from clean import clean_text


def parse_listing_page(html: str, page_url: str) -> list[str]:
    """
    Return absolute detail-page URLs for every book on a catalogue listing
    page. We only pull links here.
    """
    soup = BeautifulSoup(html, "lxml")
    urls = []
    for article in soup.select("article.product_pod"):
        link = article.select_one("h3 a")
        if link and link.get("href"):
            urls.append(urljoin(page_url, link["href"]))
    return urls


def has_next_page(html: str) -> bool:
    soup = BeautifulSoup(html, "lxml")
    return soup.select_one("li.next a") is not None


def get_next_page_url(html: str, current_url: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    next_el = soup.select_one("li.next a")
    if next_el and next_el.get("href"):
        return urljoin(current_url, next_el["href"])
    return None


def parse_detail_page(html: str, url: str) -> dict:
    """Extract every raw field from a single book's detail page."""
    soup = BeautifulSoup(html, "lxml")

    title_el = soup.select_one("div.product_main h1")
    title = clean_text(title_el.get_text()) if title_el else ""

    # Price
    price_el = soup.select_one("div.product_main p.price_color")
    price_text = clean_text(price_el.get_text()) if price_el else ""

    # Availability
    avail_el = soup.select_one("p.availability")
    availability_text = clean_text(avail_el.get_text()) if avail_el else ""

    table_rows = soup.select("table.table.table-striped tr")
    for row in table_rows:
        header = row.select_one("th")
        value = row.select_one("td")
        if header and value:
            header_text = clean_text(header.get_text())
            if header_text == "Availability":
                availability_text = clean_text(value.get_text())
                break

    # Rating
    star_el = soup.select_one("p.star-rating")
    rating_text = ""
    if star_el:
        classes = star_el.get("class", [])
        for c in classes:
            if c != "star-rating":
                rating_text = c
                break

    # Description
    desc_el = soup.select_one("#product_description ~ p")
    description = clean_text(desc_el.get_text()) if desc_el else None

    return {
        "title": title,
        "product_url": url,
        "price_text": price_text,
        "availability_text": availability_text,
        "rating_text": rating_text,
        "description": description,
    }

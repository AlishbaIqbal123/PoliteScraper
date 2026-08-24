# Polite Book Scraper

A polite, robust Python-based web scraper that extracts book data from the first three catalogue pages of the scraping sandbox [books.toscrape.com](https://books.toscrape.com).

## Target Classification

- **Target Site**: [books.toscrape.com](https://books.toscrape.com)
- **Why**: It is a public practice sandbox built specifically for web scraping instruction and practice ("We love being scraped!").
- **Scope**: Exactly the first 3 listing pages, visiting and extracting details for all 60 book pages discovered.
- **Data Collected**: Title, canonical product URL, raw price text, raw availability text, raw rating text, description, source page URL, and fetched timestamp.
- **Appropriateness**: Scraping this sandbox is entirely appropriate because the site is designed to receive automated requests for practice, does not restrict access, and rate limits are voluntarily applied by our code to maintain professional habits.

I will not reuse this code on another site without checking its rules and terms first.

## Robots.txt Check Result

- **robots.txt URL**: `https://books.toscrape.com/robots.txt`
- **Result**: Serves a **404 Not Found** response.
- **Interpretation**: By convention, a missing `robots.txt` indicates no automated access restrictions are declared by the server. However, we still explicitly handle this check and maintain polite rate limits (1.0s to 2.5s randomized delay) to practice professional bot behavior.

## Installation

This project requires **Python 3.10+**.

```bash
# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate   # On Windows
# or: source venv/bin/activate  # On macOS/Linux

# Install dependencies
pip install -r requirements.txt pydantic playwright psutil
playwright install chromium
```

## Running the Scraper

```bash
# Runs the scraper with a max crawl scope of 3 pages (60 books)
python main.py --max-pages 3
```

- **Output Files**:
  - `output/books.json`: Clean, validated records (exactly 60 items).
  - `output/books.jsonl`: Line-delimited JSON of valid records.
  - `output/books.csv`: Flattened tabular CSV representation of valid records.
  - `output/errors.json`: Logged extraction, validation, or fetch failures (containing our deliberate 404 fake page test).
  - `output/run-report.json`: Metrics report of the crawl run.
- **Logs**: `logs/scrape.log` contains detailed logs of all requests, cache hits, and parse status.

## Record Schema

Data is validated at ingest against a **Pydantic v2** schema:

```python
class Book(BaseModel):
    # The 8 Raw Fields (Stage 3)
    title: str = Field(min_length=1)
    product_url: str = Field(pattern=r"^https?://")
    price_text: str = Field(min_length=1)
    availability_text: str = Field(min_length=1)
    rating_text: str = Field(min_length=1)
    description: Optional[str] = None
    source_page: str = Field(pattern=r"^https?://")
    fetched_at: str = Field(min_length=1)

    # The Clean / Normalized Fields (Stage 4)
    price_gbp: float = Field(gt=0.0)
    in_stock: bool
    stock_count: Optional[int] = Field(default=None, ge=0)
    rating: int = Field(ge=1, le=5)
```

## Politeness Rules Followed

1. **Honest User-Agent**: We declare an identifying user agent string naming our bot structure and contact parameters (`BookScraperWorkshop/1.0 (+https://example.com/bot-info; contact=you@example.com)`).
2. **Timeouts**: Every network request has a strict 15.0-second timeout to avoid hung processes.
3. **Delay / Jitter**: We wait a minimum of 1.0s and a maximum of 2.5s (randomized jitter) between consecutive network calls to prevent hammer patterns and avoid signature patterns.
4. **Offline Cache**: Pages fetched are cached to disk under `cache/` (e.g., `cache/catalogue-page-1.html` or `cache/detail-<slug>.html`). Subsequent runs load the local files to prevent unnecessary load on the sandbox.

## Honest Limitation

Our selector extraction logic assumes a standard HTML structure (e.g. `div.product_main h1` for titles, `p.star-rating` class for ratings). If the site layout changes structure (e.g., nesting titles differently or renaming class names), the parser will fail to locate the element, returning empty raw strings which will subsequently fail validation and quarantine the record.

## Ethics Note

- Always prioritize using an official API over web scraping whenever one is available.
- Never bypass logins, paywalls, CAPTCHAs, or blocks. If a site responds with a 403 Forbidden or blocks your IP, that is a direct instruction to stop.
- Collect only the minimum data required for your application.
- Respect rate limit instructions, `robots.txt`, and terms of service.

## Verification: Sample Run Report

A sample output of `output/run-report.json` showing a complete run utilizing the local cache for all 60 books:

```json
{
  "start_time": "2026-08-24T19:11:33Z",
  "end_time": "2026-08-24T19:11:39Z",
  "duration_seconds": 6.33,
  "pages_fetched": 0,
  "cache_hits": 63,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 1
}
```

*Note: `failed_pages` is 1 because we deliberately append one fake book URL to our crawl queue to verify that detail page failures are gracefully caught, logged to `errors.json`, and skipped without killing the scraper.*

## Browser Cost Comparison (Requests vs. Playwright)

To fetch quotes on a Javascript-loaded page (`http://quotes.toscrape.com/js`), we measured requests vs. Playwright:

| Method | Request Time | Memory Overhead (Diff) | Successfully Found Quotes |
|---|---|---|---|
| **Requests (Plain HTTP)** | 1.3653s | 1.25 MiB | True (extracted from embedded script) |
| **Playwright (Browser)** | 7.4355s | 3.24 MiB | True (rendered DOM) |

- **Slowdown Factor**: **5.4x**
- **Memory Overhead Multiplier**: **2.6x**

### Why the Core Scraper Needed No Browser

In the case of `books.toscrape.com`, the books' data (titles, prices, descriptions, ratings) is already present in the initial static HTML sent directly by the server (visible via `Ctrl+U`). Driving a real browser process (like Chrome or WebKit) is completely unnecessary because there is no client-side JavaScript rendering required to paint the content. Initiating requests through a plain HTTP client uses far fewer resources (seconds vs. milliseconds, and kilobytes vs. megabytes).

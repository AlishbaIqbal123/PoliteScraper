"""
Cleaning functions: every one of these takes a raw string straight out of
the HTML and returns a typed, normalized Python value. Keeping these pure
and separately testable is the point of splitting "extract" from "clean" —
extraction answers "where is the text", cleaning answers "what does it mean".
"""

import re
from html import unescape

_WHITESPACE_RE = re.compile(r"\s+")

_RATING_WORDS = {
    "Zero": 0, "One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5,
}

_CURRENCY_SYMBOLS = {
    "\u00a3": "GBP", "$": "USD", "\u20ac": "EUR",
}


def clean_text(raw: str) -> str:
    """Collapse whitespace/newlines and unescape HTML entities."""
    if raw is None:
        return ""
    text = unescape(raw)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    return text


def parse_price(raw: str) -> tuple[float, str]:
    """'£51.77' -> (51.77, 'GBP'). Raises ValueError on unparseable input."""
    raw = clean_text(raw)
    if not raw:
        raise ValueError("empty price string")
    symbol = raw[0]
    if symbol not in _CURRENCY_SYMBOLS:
        raise ValueError(f"No valid currency symbol found in: {raw}")
    currency = _CURRENCY_SYMBOLS[symbol]
    number_part = raw[1:]
    number_part = number_part.replace(",", "").strip()
    return float(number_part), currency


def parse_availability(raw: str) -> tuple[bool, int | None]:
    """
    'In stock (22 available)' -> (True, 22)
    'In stock'                -> (True, None)
    'Out of stock'             -> (False, 0)
    """
    text = clean_text(raw)
    in_stock = text.lower().startswith("in stock")
    match = re.search(r"\((\d+)\s+available\)", text)
    count = int(match.group(1)) if match else (0 if not in_stock else None)
    return in_stock, count


def parse_rating(star_rating_class: str) -> int:
    """
    The site encodes rating as a CSS class, e.g. class="star-rating Three".
    We take the second token and map the word to an int.
    """
    tokens = star_rating_class.split()
    for token in tokens:
        if token in _RATING_WORDS:
            return _RATING_WORDS[token]
    raise ValueError(f"Could not parse rating from class: {star_rating_class!r}")


def parse_int(raw: str) -> int:
    text = clean_text(raw)
    digits = re.sub(r"[^\d]", "", text)
    if not digits:
        raise ValueError(f"No digits found in {raw!r}")
    return int(digits)

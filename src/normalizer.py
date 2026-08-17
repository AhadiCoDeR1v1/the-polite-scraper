"""Data Normalization and Schema Transformation."""

import re
from typing import Any, Dict, Optional, Tuple

from pydantic import ValidationError

from src.models import ValidatedBookRecord, ValidationErrorRecord

RATING_MAP = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
}


def normalize_price(price_str: str) -> float:
    """Extract numeric float from price string like '£51.77' or '51.77'."""
    if not price_str:
        raise ValueError("Price string is empty")
    cleaned = re.sub(r"[^\d.]", "", price_str)
    if not cleaned:
        raise ValueError(f"Could not parse numeric price from: {price_str}")
    return round(float(cleaned), 2)


def normalize_rating(rating_str: str) -> Tuple[str, int]:
    """Convert text rating like 'Three' to ('Three', 3)."""
    clean_str = rating_str.strip().capitalize()
    lower = clean_str.lower()
    stars = RATING_MAP.get(lower, 1)
    return clean_str, stars


def parse_availability(avail_str: str) -> Tuple[str, bool, Optional[int]]:
    """Parse availability text for stock status and integer quantity."""
    cleaned = " ".join(avail_str.split())
    in_stock = "in stock" in cleaned.lower()
    stock_count = None
    match = re.search(r"\(\s*(\d+)\s+available\s*\)", cleaned, re.IGNORECASE)
    if match:
        stock_count = int(match.group(1))
    return cleaned, in_stock, stock_count


def normalize_record(raw_record: Dict[str, Any]) -> Tuple[Optional[ValidatedBookRecord], Optional[ValidationErrorRecord]]:
    """
    Transform and validate a raw book dictionary into a ValidatedBookRecord.
    Returns (validated_record, None) or (None, validation_error).
    """
    url = raw_record.get("product_url", "")
    try:
        raw_price = raw_record.get("price_text", "")
        price_gbp = normalize_price(raw_price)

        raw_rating = raw_record.get("rating_text", "None")
        rating_text, rating_stars = normalize_rating(raw_rating)

        raw_avail = raw_record.get("availability_text", "")
        avail_text, in_stock, stock_count = parse_availability(raw_avail)

        desc = raw_record.get("description")
        if desc is not None:
            desc = " ".join(desc.split())
            if not desc:
                desc = None

        raw_title = raw_record.get("title", "")
        clean_title = " ".join(raw_title.split())

        record_dict = {
            "title": clean_title,
            "product_url": url,
            "price_text": raw_price,
            "price_gbp": price_gbp,
            "availability_text": avail_text,
            "in_stock": in_stock,
            "stock_count": stock_count,
            "rating_text": rating_text,
            "rating_stars": rating_stars,
            "description": desc,
            "source_page": raw_record.get("source_page", ""),
            "fetched_at": raw_record.get("fetched_at", ""),
        }

        validated = ValidatedBookRecord(**record_dict)
        return validated, None

    except (ValidationError, ValueError, Exception) as e:
        error_record = ValidationErrorRecord(
            url=url,
            error=str(e),
            raw_data=raw_record,
        )
        return None, error_record

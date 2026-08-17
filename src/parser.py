"""HTML Parser for Book Detail pages."""

import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from bs4 import BeautifulSoup


def extract_raw_record(html_content: str, product_url: str, source_page: str, fetched_at: Optional[str] = None) -> Dict[str, Any]:
    """
    Extract raw 8-field book dictionary from detail page HTML.
    Selectors are targeted specifically to article.product_page.
    """
    if fetched_at is None:
        fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    soup = BeautifulSoup(html_content, "html.parser")
    product_article = soup.select_one("article.product_page")
    if not product_article:
        # Fallback to whole soup if container is missing (e.g. in test fixture)
        product_article = soup

    # 1. Title
    title_el = product_article.select_one("h1")
    title = title_el.text.strip() if title_el else "Unknown Title"

    # 2. Price text
    price_el = product_article.select_one("p.price_color")
    price_text = price_el.text.strip() if price_el else ""
    # Normalize potential encoding artifacts like Â£ to £
    price_text = price_text.replace("Â£", "£")

    # 3. Availability text
    avail_el = product_article.select_one("p.availability")
    if avail_el:
        # Collapse multiple whitespace/newlines
        availability_text = " ".join(avail_el.text.split())
    else:
        availability_text = "Unknown"

    # 4. Rating text
    rating_el = product_article.select_one("p.star-rating")
    rating_text = "None"
    if rating_el and rating_el.get("class"):
        classes = rating_el["class"]
        for cls in classes:
            if cls.lower() != "star-rating":
                rating_text = cls.capitalize()
                break

    # 5. Description (optional: store None/null if not present)
    desc_header = product_article.select_one("#product_description")
    if desc_header:
        desc_p = desc_header.find_next_sibling("p")
        description = desc_p.text.strip() if desc_p else None
    else:
        # Check direct sibling or p in product description
        desc_p = product_article.select_one("#product_description ~ p")
        description = desc_p.text.strip() if desc_p else None

    # Construct the exact 8-field raw record
    raw_record: Dict[str, Any] = {
        "title": title,
        "product_url": product_url,
        "price_text": price_text,
        "availability_text": availability_text,
        "rating_text": rating_text,
        "description": description,
        "source_page": source_page,
        "fetched_at": fetched_at,
    }

    return raw_record

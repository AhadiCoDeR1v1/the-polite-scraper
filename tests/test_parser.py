"""Unit tests for the Polite Scraper HTML parser, normalizer, and data models."""

from pathlib import Path
from urllib.parse import urljoin
import pytest

from src.models import ValidatedBookRecord
from src.normalizer import (
    normalize_price,
    normalize_rating,
    normalize_record,
    parse_availability,
)
from src.parser import extract_raw_record
from src.storage import StorageManager

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_price_normalization():
    """Test price parsing from various currency formats."""
    assert normalize_price("£51.77") == 51.77
    assert normalize_price("£ 29.99") == 29.99
    assert normalize_price("14.50") == 14.50
    assert normalize_price("Â£100.00") == 100.00

    with pytest.raises(ValueError):
        normalize_price("")


def test_relative_to_absolute_urls():
    """Test URL resolution from catalogue pages to absolute product URLs."""
    base_page = "https://books.toscrape.com/catalogue/page-1.html"
    relative_book = "a-light-in-the-attic_1000/index.html"
    absolute_book = urljoin(base_page, relative_book)
    assert absolute_book == "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"

    relative_next = "page-2.html"
    absolute_next = urljoin(base_page, relative_next)
    assert absolute_next == "https://books.toscrape.com/catalogue/page-2.html"


def test_clean_fixture_extraction():
    """Test full record extraction and validation on clean HTML fixture."""
    fixture_html = (FIXTURES_DIR / "clean_book.html").read_text(encoding="utf-8")
    raw = extract_raw_record(
        html_content=fixture_html,
        product_url="https://books.toscrape.com/catalogue/the-clean-coder_1/index.html",
        source_page="https://books.toscrape.com/catalogue/page-1.html",
    )
    validated, error = normalize_record(raw)
    assert error is None
    assert validated is not None
    assert validated.title == "The Clean Coder: A Code of Conduct for Professional Programmers"
    assert validated.price_gbp == 29.99
    assert validated.rating_stars == 4
    assert validated.in_stock is True
    assert validated.stock_count == 15
    assert "Robert C. Martin" in validated.description


def test_missing_description_fixture():
    """Test that missing descriptions are stored as None/null without inventing text."""
    fixture_html = (FIXTURES_DIR / "missing_description_book.html").read_text(encoding="utf-8")
    raw = extract_raw_record(
        html_content=fixture_html,
        product_url="https://books.toscrape.com/catalogue/mystery-no-desc_2/index.html",
        source_page="https://books.toscrape.com/catalogue/page-1.html",
    )
    validated, error = normalize_record(raw)
    assert error is None
    assert validated is not None
    assert validated.description is None
    assert validated.title == "Mystery Without Description"
    assert validated.price_gbp == 14.50
    assert validated.rating_stars == 2


def test_whitespace_normalization_fixture():
    """Test cleaning and collapsing of messy whitespace in titles and paragraphs."""
    fixture_html = (FIXTURES_DIR / "whitespace_book.html").read_text(encoding="utf-8")
    raw = extract_raw_record(
        html_content=fixture_html,
        product_url="https://books.toscrape.com/catalogue/messy-whitespace_3/index.html",
        source_page="https://books.toscrape.com/catalogue/page-1.html",
    )
    validated, error = normalize_record(raw)
    assert error is None
    assert validated is not None
    assert validated.title == "Messy Whitespace Book Title"
    assert validated.price_gbp == 99.00
    assert validated.stock_count == 8
    assert validated.rating_stars == 5
    assert validated.description == "This paragraph has excessive whitespace and newlines."


def test_malformed_html_fixture():
    """Test parser resilience on malformed HTML without crashing."""
    fixture_html = (FIXTURES_DIR / "malformed_book.html").read_text(encoding="utf-8")
    raw = extract_raw_record(
        html_content=fixture_html,
        product_url="https://books.toscrape.com/catalogue/broken_4/index.html",
        source_page="https://books.toscrape.com/catalogue/page-1.html",
    )
    validated, error = normalize_record(raw)
    assert error is None
    assert validated is not None
    assert validated.title == "Broken HTML Structure"
    assert validated.price_gbp == 12.34
    assert validated.rating_stars == 1


def test_duplicate_url_deduplication(tmp_path):
    """Test storage manager idempotency and deduplication on canonical product_url."""
    storage = StorageManager(output_dir=tmp_path)
    book1 = ValidatedBookRecord(
        title="Duplicate Book",
        product_url="https://books.toscrape.com/catalogue/dup_1/index.html",
        price_text="£10.00",
        price_gbp=10.00,
        availability_text="In stock",
        in_stock=True,
        stock_count=5,
        rating_text="Three",
        rating_stars=3,
        description="Duplicate",
        source_page="https://books.toscrape.com/catalogue/page-1.html",
        fetched_at="2026-08-17T23:00:00Z",
    )
    # Save a list with duplicate items
    target_json = tmp_path / "books.json"
    storage.save_books_json([book1, book1, book1], file_path=target_json)

    import json
    saved = json.loads(target_json.read_text())
    assert len(saved) == 1
    assert saved[0]["product_url"] == "https://books.toscrape.com/catalogue/dup_1/index.html"

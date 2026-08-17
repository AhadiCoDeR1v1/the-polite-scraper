"""Pydantic schemas for data validation and reporting."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class RawBookRecord(BaseModel):
    """Raw record as extracted directly from HTML."""
    title: str = Field(..., description="The title of the book")
    product_url: str = Field(..., description="Absolute canonical URL of the book detail page")
    price_text: str = Field(..., description="Raw price string including currency symbol (e.g. £51.77)")
    availability_text: str = Field(..., description="Raw availability text (e.g. In stock (22 available))")
    rating_text: str = Field(..., description="Raw textual star rating (e.g. Three)")
    description: Optional[str] = Field(None, description="Product description paragraph or null if missing")
    source_page: str = Field(..., description="Catalogue provenance URL where link was discovered")
    fetched_at: str = Field(..., description="ISO 8601 UTC timestamp of fetch")


class ValidatedBookRecord(BaseModel):
    """Normalized, validated book record safe for downstream storage and analytics."""
    title: str = Field(..., min_length=1, description="Non-empty book title")
    product_url: str = Field(..., description="Canonical HTTPS product URL")
    price_text: str = Field(..., description="Preserved original raw price string")
    price_gbp: float = Field(..., ge=0.0, description="Normalized numeric price in GBP")
    availability_text: str = Field(..., description="Cleaned availability string")
    in_stock: bool = Field(..., description="Boolean flag derived from availability")
    stock_count: Optional[int] = Field(None, ge=0, description="Extracted quantity in stock if available")
    rating_text: str = Field(..., description="Capitalized text rating (e.g. Three)")
    rating_stars: int = Field(..., ge=1, le=5, description="Normalized integer star rating (1-5)")
    description: Optional[str] = Field(None, description="Cleaned description or null")
    source_page: str = Field(..., description="Catalogue provenance URL")
    fetched_at: str = Field(..., description="ISO 8601 UTC timestamp")

    @field_validator("product_url")
    @classmethod
    def validate_https_url(cls, v: str) -> str:
        if not v.startswith("https://") and not v.startswith("http://"):
            raise ValueError(f"product_url must be an absolute HTTP/HTTPS URL, got: {v}")
        return v


class ValidationErrorRecord(BaseModel):
    """Record describing a validation failure."""
    url: str
    error: str
    raw_data: Dict[str, Any]


class RunReport(BaseModel):
    """Honest run metrics report generated at the end of every scrape."""
    start_time: str
    end_time: str
    duration_seconds: float
    catalogue_pages_visited: int
    pages_fetched: int
    cache_hits: int
    total_discovered: int
    valid_records: int
    invalid_records: int
    failed_pages: int
    failed_urls: List[str] = Field(default_factory=list)

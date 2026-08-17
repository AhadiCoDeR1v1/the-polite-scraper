"""Storage module for JSON and CSV output, with idempotency and change detection."""

import csv
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import BOOKS_CSV_PATH, BOOKS_JSON_PATH, ERRORS_JSON_PATH, OUTPUT_DIR
from src.models import ValidatedBookRecord, ValidationErrorRecord


class StorageManager:
    """Manages file storage ensuring idempotency and format exports."""

    def __init__(self, output_dir: Path = OUTPUT_DIR):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save_books_json(self, records: List[ValidatedBookRecord], file_path: Path = BOOKS_JSON_PATH) -> None:
        """
        Save validated book records to JSON.
        Ensures idempotency by deduplicating on canonical product_url.
        """
        # Deduplicate preserving order
        seen_urls = set()
        unique_records = []
        for r in records:
            if r.product_url not in seen_urls:
                seen_urls.add(r.product_url)
                unique_records.append(r.model_dump())

        file_path.write_text(json.dumps(unique_records, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[STORAGE] Saved {len(unique_records)} validated records to {file_path.name}")

    def save_errors_json(self, errors: List[ValidationErrorRecord], file_path: Path = ERRORS_JSON_PATH) -> None:
        """Save any schema validation failures to errors.json."""
        if not errors:
            if file_path.exists():
                file_path.unlink()
            return

        serialized = [err.model_dump() for err in errors]
        file_path.write_text(json.dumps(serialized, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[STORAGE] Saved {len(errors)} validation errors to {file_path.name}")

    def save_books_csv(self, records: List[ValidatedBookRecord], file_path: Path = BOOKS_CSV_PATH) -> None:
        """
        Save validated records to flat CSV (Extra feature).
        Null/None values are rendered as empty strings.
        """
        if not records:
            return

        fieldnames = [
            "title",
            "product_url",
            "price_text",
            "price_gbp",
            "availability_text",
            "in_stock",
            "stock_count",
            "rating_text",
            "rating_stars",
            "description",
            "source_page",
            "fetched_at",
        ]

        with open(file_path, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for r in records:
                row = r.model_dump()
                # Ensure null descriptions or stock counts format cleanly
                if row.get("description") is None:
                    row["description"] = ""
                if row.get("stock_count") is None:
                    row["stock_count"] = ""
                writer.writerow(row)

        print(f"[STORAGE (EXTRA)] Exported {len(records)} records to {file_path.name}")

    def compute_change_detection(self, new_records: List[ValidatedBookRecord], previous_json_path: Path = BOOKS_JSON_PATH) -> Dict[str, int]:
        """
        Compare new records against previous run by computing SHA256 hashes (Extra feature).
        Returns counts: new, changed, unchanged, gone.
        """
        if not previous_json_path.exists():
            return {
                "new": len(new_records),
                "changed": 0,
                "unchanged": 0,
                "gone": 0,
            }

        try:
            prev_data = json.loads(previous_json_path.read_text(encoding="utf-8"))
            prev_map = {item["product_url"]: hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest() for item in prev_data}
        except Exception:
            prev_map = {}

        new_map = {r.product_url: hashlib.sha256(json.dumps(r.model_dump(), sort_keys=True).encode()).hexdigest() for r in new_records}

        new_count = 0
        changed_count = 0
        unchanged_count = 0
        gone_count = 0

        for url, h in new_map.items():
            if url not in prev_map:
                new_count += 1
            elif prev_map[url] == h:
                unchanged_count += 1
            else:
                changed_count += 1

        for url in prev_map:
            if url not in new_map:
                gone_count += 1

        return {
            "new": new_count,
            "changed": changed_count,
            "unchanged": unchanged_count,
            "gone": gone_count,
        }

"""CSV exporter implementation."""

import csv
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from finstat.core.logging import get_logger
from finstat.db.repository import Repository
from finstat.models import Extraction

from .base import BaseExporter

log = get_logger(__name__)


class CsvExporter(BaseExporter):
    """
    Export extractions to CSV format.

    Flattens nested JSON data for CSV compatibility.
    """

    def export(
        self,
        extractions: Sequence[Extraction],
        output_path: Path,
        repo: Repository,
    ) -> None:
        """Export extractions to a CSV file."""
        if not extractions:
            # Create empty file with headers
            output_path.touch()
            return

        # Collect all field names from extractions
        all_fields: set[str] = set()
        for extraction in extractions:
            all_fields.update(self._flatten_dict(extraction.extracted_data).keys())

        # Standard columns plus dynamic fields
        base_columns = [
            "document_id",
            "schema_name",
            "schema_version",
            "extracted_at",
            "document_url",
            "document_title",
            "filing_date",
        ]
        data_columns = sorted(all_fields)
        all_columns = base_columns + data_columns

        # Write CSV
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_columns)
            writer.writeheader()

            for extraction in extractions:
                row = self._build_row(extraction, repo)
                writer.writerow(row)

        log.debug("CSV export complete", rows=len(extractions))

    def _build_row(self, extraction: Extraction, repo: Repository) -> dict[str, Any]:
        """Build a row dictionary for an extraction."""
        # Get document info
        doc = extraction.document

        row = {
            "document_id": extraction.document_id,
            "schema_name": extraction.schema_name,
            "schema_version": extraction.schema_version,
            "extracted_at": extraction.extracted_at.isoformat() if extraction.extracted_at else "",
            "document_url": doc.canonical_url if doc else "",
            "document_title": doc.title if doc else "",
            "filing_date": doc.filing_date.isoformat() if doc and doc.filing_date else "",
        }

        # Add flattened extraction data
        flattened = self._flatten_dict(extraction.extracted_data)
        row.update(flattened)

        return row

    def _flatten_dict(
        self,
        data: dict[str, Any],
        prefix: str = "",
    ) -> dict[str, Any]:
        """Flatten nested dictionary for CSV compatibility."""
        result = {}

        for key, value in data.items():
            full_key = f"{prefix}{key}" if prefix else key

            if value is None:
                result[full_key] = ""
            elif isinstance(value, dict):
                result.update(self._flatten_dict(value, f"{full_key}."))
            elif isinstance(value, list):
                if value and isinstance(value[0], dict):
                    # Complex list - serialize as JSON string
                    import json

                    result[full_key] = json.dumps(value)
                else:
                    # Simple list - join with semicolons
                    result[full_key] = "; ".join(str(v) for v in value)
            else:
                result[full_key] = value

        return result

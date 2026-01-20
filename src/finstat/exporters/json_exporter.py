"""JSON exporter implementation."""

import json
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from finstat.core.logging import get_logger
from finstat.db.repository import Repository
from finstat.models import Extraction

from .base import BaseExporter

log = get_logger(__name__)


class JsonExporter(BaseExporter):
    """
    Export extractions to JSON format.

    Produces a JSON array of extraction records.
    """

    def export(
        self,
        extractions: Sequence[Extraction],
        output_path: Path,
        repo: Repository,
    ) -> None:
        """Export extractions to a JSON file."""
        records = []

        for extraction in extractions:
            record = self._build_record(extraction, repo)
            records.append(record)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, default=self._json_serializer)

        log.debug("JSON export complete", records=len(records))

    def _build_record(self, extraction: Extraction, repo: Repository) -> dict[str, Any]:
        """Build a record dictionary for an extraction."""
        doc = extraction.document

        return {
            "extraction": {
                "id": extraction.id,
                "schema_name": extraction.schema_name,
                "schema_version": extraction.schema_version,
                "llm_model": extraction.llm_model,
                "extracted_at": extraction.extracted_at,
                "data": extraction.extracted_data,
                "evidence": extraction.evidence,
                "confidence_score": extraction.confidence_score,
                "validation_errors": extraction.validation_errors,
            },
            "document": {
                "id": extraction.document_id,
                "url": doc.canonical_url if doc else None,
                "title": doc.title if doc else None,
                "doc_type": doc.doc_type if doc else None,
                "filing_date": doc.filing_date if doc else None,
                "status": doc.status.value if doc else None,
            },
            "usage": {
                "input_tokens": extraction.input_tokens,
                "output_tokens": extraction.output_tokens,
                "extraction_time_ms": extraction.extraction_time_ms,
            },
        }

    def _json_serializer(self, obj: Any) -> Any:
        """Custom JSON serializer for non-serializable types."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, date):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

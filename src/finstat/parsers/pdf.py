"""PDF parser using PyMuPDF."""

from pathlib import Path

import pymupdf  # type: ignore[import-untyped]

from finstat.core.exceptions import (
    CorruptedDocumentError,
    EmptyDocumentError,
    EncryptedDocumentError,
)
from finstat.core.logging import get_logger
from finstat.pipeline.types import ParsedDocument

from .base import BaseParser

log = get_logger(__name__)


class PdfParser(BaseParser):
    """
    PDF parser using PyMuPDF (fitz).

    Extracts text content from PDF documents.
    """

    @property
    def name(self) -> str:
        return "pymupdf"

    @property
    def version(self) -> str:
        return str(pymupdf.version[0])

    def parse(self, document_id: int, file_path: Path | str) -> ParsedDocument:
        """
        Parse a PDF document and extract text.

        Args:
            document_id: ID of the document in the database.
            file_path: Path to the PDF file.

        Returns:
            ParsedDocument with extracted text.

        Raises:
            CorruptedDocumentError: If the PDF is corrupted.
            EncryptedDocumentError: If the PDF is encrypted.
            EmptyDocumentError: If no text could be extracted.
        """
        file_path = Path(file_path)
        log.info("Parsing PDF", path=str(file_path))

        try:
            doc = pymupdf.open(file_path)
        except Exception as e:
            raise CorruptedDocumentError(f"Could not open PDF: {e}") from e

        try:
            # Check for encryption
            if doc.is_encrypted:
                raise EncryptedDocumentError("PDF is password-protected")

            # Extract text from all pages
            text_parts = []
            for page_num, page in enumerate(doc):
                try:
                    text = page.get_text()
                    if text.strip():
                        text_parts.append(text)
                except Exception as e:
                    log.warning(
                        "Failed to extract text from page",
                        page=page_num,
                        error=str(e),
                    )

            page_count = len(doc)
            doc.close()

            # Combine all text
            full_text = "\n\n".join(text_parts)

            if not full_text.strip():
                raise EmptyDocumentError("No text content extracted from PDF")

            log.info(
                "PDF parsed successfully",
                pages=page_count,
                text_length=len(full_text),
            )

            return ParsedDocument(
                document_id=document_id,
                text=full_text,
                page_count=page_count,
                parser_name=self.name,
                parser_version=self.version,
            )

        except (CorruptedDocumentError, EncryptedDocumentError, EmptyDocumentError):
            raise
        except Exception as e:
            raise CorruptedDocumentError(f"Failed to parse PDF: {e}") from e

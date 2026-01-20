"""Parsers module - document text extraction."""

from finstat.core.exceptions import UnsupportedFormatError

from .base import BaseParser
from .pdf import PdfParser


def get_parser_for_mime_type(mime_type: str) -> BaseParser:
    """Factory function to get the appropriate parser for a MIME type."""
    parsers = {
        "application/pdf": PdfParser,
    }

    # Normalize MIME type
    mime_type = mime_type.lower().split(";")[0].strip()

    parser_class = parsers.get(mime_type)
    if parser_class is None:
        raise UnsupportedFormatError(f"No parser for MIME type: {mime_type}")

    return parser_class()


__all__ = [
    "BaseParser",
    "PdfParser",
    "get_parser_for_mime_type",
]

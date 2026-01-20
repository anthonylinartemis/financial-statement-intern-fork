"""Tests for PDF parser."""

from pathlib import Path

import pytest

from finstat.core.exceptions import CorruptedDocumentError
from finstat.parsers.pdf import PdfParser


class TestPdfParser:
    """Tests for PdfParser."""

    def test_parser_name_and_version(self):
        """Test parser name and version properties."""
        parser = PdfParser()
        assert parser.name == "pymupdf"
        assert parser.version is not None

    def test_parse_nonexistent_file(self):
        """Test parsing a file that doesn't exist."""
        parser = PdfParser()

        with pytest.raises(CorruptedDocumentError):
            parser.parse(1, Path("/nonexistent/file.pdf"))

    def test_parse_invalid_file(self, tmp_path):
        """Test parsing an invalid PDF file."""
        parser = PdfParser()

        # Create an invalid PDF
        invalid_pdf = tmp_path / "invalid.pdf"
        invalid_pdf.write_text("This is not a PDF")

        with pytest.raises(CorruptedDocumentError):
            parser.parse(1, invalid_pdf)

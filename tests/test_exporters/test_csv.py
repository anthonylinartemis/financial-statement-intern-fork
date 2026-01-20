"""Tests for CSV exporter."""

import csv
from datetime import datetime
from unittest.mock import Mock

from finstat.exporters.csv_exporter import CsvExporter


class TestCsvExporter:
    """Tests for CsvExporter."""

    def test_flatten_dict_simple(self):
        """Test flattening a simple dictionary."""
        exporter = CsvExporter()
        data = {"name": "Test", "value": 42}

        result = exporter._flatten_dict(data)

        assert result == {"name": "Test", "value": 42}

    def test_flatten_dict_nested(self):
        """Test flattening a nested dictionary."""
        exporter = CsvExporter()
        data = {
            "name": "Test",
            "nested": {"a": 1, "b": 2},
        }

        result = exporter._flatten_dict(data)

        assert result["name"] == "Test"
        assert result["nested.a"] == 1
        assert result["nested.b"] == 2

    def test_flatten_dict_list(self):
        """Test flattening a dictionary with a list."""
        exporter = CsvExporter()
        data = {"items": ["a", "b", "c"]}

        result = exporter._flatten_dict(data)

        assert result["items"] == "a; b; c"

    def test_flatten_dict_none(self):
        """Test flattening a dictionary with None values."""
        exporter = CsvExporter()
        data = {"name": "Test", "empty": None}

        result = exporter._flatten_dict(data)

        assert result["name"] == "Test"
        assert result["empty"] == ""

    def test_export_empty(self, tmp_path):
        """Test exporting empty extraction list."""
        exporter = CsvExporter()
        output_path = tmp_path / "test.csv"
        repo = Mock()

        exporter.export([], output_path, repo)

        assert output_path.exists()

    def test_export_with_data(self, tmp_path):
        """Test exporting extractions with data."""
        exporter = CsvExporter()
        output_path = tmp_path / "test.csv"
        repo = Mock()

        # Create mock extraction
        mock_extraction = Mock()
        mock_extraction.document_id = 1
        mock_extraction.schema_name = "test_schema"
        mock_extraction.schema_version = "1.0.0"
        mock_extraction.extracted_at = datetime(2024, 1, 15, 12, 0, 0)
        mock_extraction.extracted_data = {"title": "Test Document"}
        mock_extraction.document = Mock(
            canonical_url="https://example.com/doc.pdf",
            title="Test Doc",
            filing_date=None,
        )

        exporter.export([mock_extraction], output_path, repo)

        # Verify CSV content
        with open(output_path) as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 1
        assert rows[0]["schema_name"] == "test_schema"
        assert rows[0]["title"] == "Test Document"

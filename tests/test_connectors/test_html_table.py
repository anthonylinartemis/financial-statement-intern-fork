"""Tests for HTML table connector."""

from unittest.mock import patch

import pytest

from finstat.connectors.html_table import HtmlTableConnector
from finstat.core.config import SourceConfig


@pytest.fixture
def source_config(config_loader) -> SourceConfig:
    """Get test source configuration."""
    return config_loader.load_source("test_source")


class TestHtmlTableConnector:
    """Tests for HtmlTableConnector."""

    def test_parse_page(self, source_config, sample_html):
        """Test parsing HTML page for document candidates."""
        connector = HtmlTableConnector(source_config)
        candidates = connector._parse_page(sample_html)

        assert len(candidates) == 2
        assert candidates[0].title == "Q4 2023 Results"
        assert candidates[0].doc_type == "SEC_8K"
        assert candidates[1].title == "Management Change"

    def test_determine_doc_type(self, source_config):
        """Test document type determination from text."""
        connector = HtmlTableConnector(source_config)

        assert connector._determine_doc_type("8-K Filing") == "SEC_8K"
        assert connector._determine_doc_type("Form 8-K") == "SEC_8K"
        assert connector._determine_doc_type("Unknown") is None

    def test_parse_row_with_missing_link(self, source_config):
        """Test that rows without links are skipped."""
        connector = HtmlTableConnector(source_config)

        from bs4 import BeautifulSoup

        html = "<tr><td>2024-01-15</td><td>No Link Here</td><td>8-K</td></tr>"
        soup = BeautifulSoup(html, "lxml")
        row = soup.find("tr")

        result = connector._parse_row(row, source_config.discovery.selectors)
        assert result is None

    @patch("finstat.connectors.html_table.HtmlTableConnector._get_page")
    def test_discover(self, mock_get_page, source_config, sample_html):
        """Test discovery method."""
        mock_get_page.return_value = sample_html
        connector = HtmlTableConnector(source_config)

        candidates = connector.discover()

        assert len(candidates) == 2
        mock_get_page.assert_called_once_with(source_config.base_url)

    def test_rate_limiting(self, source_config):
        """Test that rate limiting is enforced."""
        connector = HtmlTableConnector(source_config)
        connector._last_request_time = 0

        import time

        start = time.time()
        connector._rate_limit()
        connector._rate_limit()
        elapsed = time.time() - start

        # Should have waited at least one interval
        assert elapsed >= 1.0 / source_config.rate_limit.requests_per_second

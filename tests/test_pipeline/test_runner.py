"""Tests for pipeline runner."""

from datetime import date, timedelta

from finstat.pipeline.runner import PipelineRunner
from finstat.pipeline.types import DocumentCandidate


class TestPipelineRunner:
    """Tests for PipelineRunner."""

    def test_filter_candidates_by_type(self, config_loader):
        """Test filtering candidates by document type."""
        runner = PipelineRunner(config_loader)

        candidates = [
            DocumentCandidate(
                source_name="test",
                url="https://example.com/1.pdf",
                title="Doc 1",
                doc_type="SEC_8K",
                filing_date=date.today(),
            ),
            DocumentCandidate(
                source_name="test",
                url="https://example.com/2.pdf",
                title="Doc 2",
                doc_type="SEC_10K",
                filing_date=date.today(),
            ),
        ]

        filtered = runner._filter_candidates(
            candidates,
            include_types=["SEC_8K"],
            exclude_types=[],
            cutoff_date=date.today() - timedelta(days=30),
        )

        assert len(filtered) == 1
        assert filtered[0].doc_type == "SEC_8K"

    def test_filter_candidates_by_date(self, config_loader):
        """Test filtering candidates by date."""
        runner = PipelineRunner(config_loader)

        candidates = [
            DocumentCandidate(
                source_name="test",
                url="https://example.com/1.pdf",
                title="Recent",
                doc_type="SEC_8K",
                filing_date=date.today(),
            ),
            DocumentCandidate(
                source_name="test",
                url="https://example.com/2.pdf",
                title="Old",
                doc_type="SEC_8K",
                filing_date=date.today() - timedelta(days=60),
            ),
        ]

        filtered = runner._filter_candidates(
            candidates,
            include_types=[],
            exclude_types=[],
            cutoff_date=date.today() - timedelta(days=30),
        )

        assert len(filtered) == 1
        assert filtered[0].title == "Recent"

    def test_filter_candidates_exclude_types(self, config_loader):
        """Test excluding document types."""
        runner = PipelineRunner(config_loader)

        candidates = [
            DocumentCandidate(
                source_name="test",
                url="https://example.com/1.pdf",
                title="Doc 1",
                doc_type="SEC_8K",
                filing_date=date.today(),
            ),
            DocumentCandidate(
                source_name="test",
                url="https://example.com/2.pdf",
                title="Doc 2",
                doc_type="EXCLUDED",
                filing_date=date.today(),
            ),
        ]

        filtered = runner._filter_candidates(
            candidates,
            include_types=[],
            exclude_types=["EXCLUDED"],
            cutoff_date=date.today() - timedelta(days=30),
        )

        assert len(filtered) == 1
        assert filtered[0].doc_type == "SEC_8K"

"""Base extractor class."""

from abc import ABC, abstractmethod

from finstat.pipeline.types import ExtractionResult


class BaseExtractor(ABC):
    """
    Abstract base class for data extractors.

    Extractors are responsible for pulling structured data from document text.
    """

    @abstractmethod
    def extract(self, document_id: int, text: str) -> ExtractionResult:
        """
        Extract structured data from document text.

        Args:
            document_id: ID of the document in the database.
            text: Parsed text content of the document.

        Returns:
            ExtractionResult with extracted data and evidence.
        """
        pass
